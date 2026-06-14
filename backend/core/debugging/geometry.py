from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from math import sqrt
from statistics import mean, pstdev
from typing import Any

from backend.core.extraction.geometry import collect_bbox_geometry_issues, normalize_bbox
from backend.models import Block, BoundingBox, CandidateHeading, Document, Page, ReadingOrderNode, Region, Section, UnknownRegion


@dataclass(slots=True)
class DocumentBundle:
    raw: Document | None = None
    normalized: Document | None = None
    ordered: Document | None = None
    grouped: Document | None = None


def build_geometry_debug_payload(bundle: DocumentBundle, *, zoom: float = 1.0, compare_bundles: list[DocumentBundle] | None = None) -> dict[str, Any]:
    base_document = bundle.grouped or bundle.ordered or bundle.normalized or bundle.raw
    if base_document is None:
        return {
            "documentId": "",
            "pages": [],
            "metrics": {},
            "comparisons": [],
        }

    raw_document = bundle.raw or base_document
    normalized_document = bundle.normalized or base_document
    grouped_document = bundle.grouped or bundle.ordered or base_document

    block_lookup = _block_lookup(raw_document)
    page_lookup = {page.page_index: page for page in normalized_document.pages}
    heading_feature_overlays = _build_heading_feature_overlay_index(raw_document)

    # Reconstruct entry interior structural coherence on the fly for visualization
    blocks = []
    for p in raw_document.pages:
        blocks.extend(p.blocks)

    entries = []
    if blocks:
        try:
            from backend.core.entries.pipeline import EntryPipeline
            pipeline = EntryPipeline()
            _, entries = pipeline.run(blocks)
        except Exception:
            pass

    pages = []
    all_widths: list[float] = []
    all_heights: list[float] = []
    all_x0: list[float] = []
    all_y0: list[float] = []
    total_region_count = len(grouped_document.regions)

    for page_index, page in page_lookup.items():
        viewport_width = (page.width or 0.0) * zoom
        viewport_height = (page.height or 0.0) * zoom
        page_blocks = _page_blocks(raw_document, page_index)
        page_regions = [region for region in grouped_document.regions if region.page_index == page_index]
        page_nodes = [node for node in grouped_document.reading_order_nodes if node.page_index == page_index]
        page_unknowns = [region for region in grouped_document.unknown_regions if region.page_index == page_index]

        overlays = []
        overlays.extend(
            _build_block_overlays(
                page_blocks,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
            )
        )
        overlays.extend(
            _build_heading_feature_overlays(
                heading_feature_overlays.get(page_index, []),
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
                block_lookup=block_lookup,
            )
        )
        overlays.extend(
            _build_region_overlays(
                page_regions,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
                block_lookup=block_lookup,
            )
        )
        overlays.extend(
            _build_reading_order_overlays(
                page_nodes,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
                block_lookup=block_lookup,
            )
        )
        overlays.extend(
            _build_unknown_overlays(
                page_unknowns,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
            )
        )
        overlays.extend(
            _build_heading_overlays(
                grouped_document.candidate_headings,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
            )
        )
        overlays.extend(
            _build_section_overlays(
                [section for section in grouped_document.sections if section.start_page <= page_index <= section.end_page],
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
                page_regions={region.region_id: region for region in grouped_document.regions},
                page_unknowns={unknown.unknown_region_id: unknown for unknown in grouped_document.unknown_regions},
                all_regions=grouped_document.regions,
                all_unknown_regions=grouped_document.unknown_regions,
                block_lookup=block_lookup,
                ownership_assignments=grouped_document.metadata.get("ownership", {}).get("assignments", []),
            )
        )

        page_block_indices = {getattr(b, "block_index", idx) for idx, b in enumerate(page_blocks)}
        overlays.extend(
            _build_entry_interior_overlays(
                entries,
                blocks,
                page_block_indices,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=base_document.document_id,
            )
        )
        # Inject custom pre-generated overlays (e.g., from OverlayProjectionStage)
        if grouped_document.metadata and "semantic_overlay" in grouped_document.metadata:
            custom_overlays = grouped_document.metadata["semantic_overlay"].get("overlays", [])
            for co in custom_overlays:
                if co.get("pageIndex") == page_index:
                    norm_bbox = co.get("normalizedBBox", co["bbox"])
                    vp_bbox = {
                        "x0": norm_bbox["x0"] * viewport_width,
                        "y0": norm_bbox["y0"] * viewport_height,
                        "x1": norm_bbox["x1"] * viewport_width,
                        "y1": norm_bbox["y1"] * viewport_height,
                    }
                    transforms = [
                        {
                            "stage": "raw_to_normalized",
                            "inputBBox": co["bbox"],
                            "outputBBox": norm_bbox,
                            "calculation": {
                                "xScale": 1.0 / max(page.width or 1.0, 1.0),
                                "yScale": 1.0 / max(page.height or 1.0, 1.0)
                            }
                        },
                        {
                            "stage": "normalized_to_viewport",
                            "inputBBox": norm_bbox,
                            "outputBBox": vp_bbox,
                            "calculation": {
                                "xScale": viewport_width,
                                "yScale": viewport_height
                            }
                        }
                    ]
                    overlays.append({
                        "id": co["id"],
                        "kind": co["kind"],
                        "pageIndex": page_index,
                        "bbox": co["bbox"],
                        "rawBBox": co["bbox"],
                        "normalizedBBox": norm_bbox,
                        "viewportBBox": vp_bbox,
                        "pageWidth": page.width,
                        "pageHeight": page.height,
                        "viewportWidth": viewport_width,
                        "viewportHeight": viewport_height,
                        "zoom": zoom,
                        "sourcePdfId": base_document.document_id,
                        "fontSize": None,
                        "textPreview": co.get("textPreview"),
                        "label": co.get("label"),
                        "confidence": co.get("confidence"),
                        "metadata": co.get("metadata", {}),
                        "transformChain": transforms,
                        "validationIssues": []
                    })

        page_widths = [overlay["bbox"]["x1"] - overlay["bbox"]["x0"] for overlay in overlays if overlay.get("bbox")]
        page_heights = [overlay["bbox"]["y1"] - overlay["bbox"]["y0"] for overlay in overlays if overlay.get("bbox")]
        all_widths.extend(page_widths)
        all_heights.extend(page_heights)
        all_x0.extend([overlay["bbox"]["x0"] for overlay in overlays if overlay.get("bbox")])
        all_y0.extend([overlay["bbox"]["y0"] for overlay in overlays if overlay.get("bbox")])

        pages.append(
            {
                "pageIndex": page_index,
                "width": page.width,
                "height": page.height,
                "rotation": page.rotation,
                "viewportWidth": viewport_width,
                "viewportHeight": viewport_height,
                "overlayCount": len(overlays),
                "rawBlockCount": len(page_blocks),
                "regionCount": len(page_regions),
                "readingOrderCount": len(page_nodes),
                "headingCount": len([heading for heading in grouped_document.candidate_headings if heading.page_index == page_index]),
                "unknownRegionCount": len(page_unknowns),
                "overlays": overlays,
            }
        )

    metrics = _geometry_metrics(all_widths, all_heights, all_x0, all_y0, total_region_count=total_region_count, page_count=len(pages))

    comparisons = []
    for compare_bundle in compare_bundles or []:
        compare_document = compare_bundle.grouped or compare_bundle.ordered or compare_bundle.normalized or compare_bundle.raw
        if compare_document is None:
            continue
        compare_metrics = _document_geometry_summary(compare_document, zoom=zoom)
        comparisons.append(compare_metrics)

    return {
        "documentId": base_document.document_id,
        "sourcePdfId": base_document.metadata.get("source_pdf_id", base_document.document_id),
        "parserVersion": base_document.parser_version,
        "pageCount": base_document.page_count,
        "pages": pages,
        "metrics": metrics,
        "comparisons": comparisons,
    }


def _document_geometry_summary(document: Document, *, zoom: float) -> dict[str, Any]:
    widths: list[float] = []
    heights: list[float] = []
    x0s: list[float] = []
    y0s: list[float] = []

    for page in document.pages:
        for block in page.blocks:
            bbox = block.raw_bbox or block.bbox
            widths.append(bbox.width)
            heights.append(bbox.height)
            x0s.append(bbox.x0)
            y0s.append(bbox.y0)

    return {
        "documentId": document.document_id,
        "pageCount": document.page_count,
        "pageDimensions": [{"pageIndex": page.page_index, "width": page.width, "height": page.height} for page in document.pages],
        "metrics": _geometry_metrics(widths, heights, x0s, y0s, total_region_count=len(document.regions), page_count=document.page_count),
        "zoom": zoom,
        "bboxHistogram": {
            "widths": _histogram(widths),
            "heights": _histogram(heights),
            "x0": _histogram(x0s),
            "y0": _histogram(y0s),
        },
    }


def _build_block_overlays(blocks: list[Block], *, page: Page, viewport_width: float, viewport_height: float, zoom: float, source_pdf_id: str) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for index, block in enumerate(blocks):
        raw_bbox = block.raw_bbox or block.bbox
        normalized_bbox = block.normalized_bbox or normalize_bbox(raw_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
        overlays.append(
            _build_overlay_payload(
                overlay_id=block.block_id,
                kind="raw",
                page_index=page.page_index,
                raw_bbox=raw_bbox,
                normalized_bbox=normalized_bbox,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=index,
                font_size=_block_font_size(block),
                text_preview=_text_preview(block.text),
                trace_id=None,
            )
        )
    return overlays


def _build_heading_feature_overlay_index(document: Document) -> dict[int, list[dict[str, Any]]]:
    """Build instrumentation records without making heading decisions."""
    from backend.semantic.heading_detection_v2 import FeatureExtractor, PermissiveFilter

    candidates = PermissiveFilter.filter_batch(FeatureExtractor(document).extract_all_features())
    by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for candidate in candidates:
        record = asdict(candidate.features)
        record["excluded_reason"] = candidate.excluded_reason
        by_page[candidate.features.page_index].append(record)
    return by_page


def _build_heading_feature_overlays(
    feature_records: list[dict[str, Any]],
    *,
    page: Page,
    viewport_width: float,
    viewport_height: float,
    zoom: float,
    source_pdf_id: str,
    block_lookup: dict[str, Block],
) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for record in feature_records:
        block = block_lookup.get(record["block_id"])
        if block is None:
            continue
        raw_bbox = block.raw_bbox or block.bbox
        normalized_bbox = block.normalized_bbox or normalize_bbox(
            raw_bbox,
            page_width=page.width or 1.0,
            page_height=page.height or 1.0,
        )
        font_label = f"{record['font_size']:.1f}pt" if record["font_size"] is not None else "no font"
        style_label = " bold" if record["is_bold"] else ""
        exclusion_label = f" excluded:{record['excluded_reason']}" if record["excluded_reason"] else ""
        overlays.append(
            _build_overlay_payload(
                overlay_id=f"heading-feature-{block.block_id}",
                kind="heading-feature",
                page_index=page.page_index,
                raw_bbox=raw_bbox,
                normalized_bbox=normalized_bbox,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=record["block_index"],
                font_size=record["font_size"],
                text_preview=_text_preview(record["text"]),
                label=f"FEATURES: {font_label}{style_label}, {record['word_count']}w{exclusion_label}",
                trace_id=None,
                extra_metadata=record,
            )
        )
    return overlays


def _build_region_overlays(regions: list[Region], *, page: Page, viewport_width: float, viewport_height: float, zoom: float, source_pdf_id: str, block_lookup: dict[str, Block]) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for index, region in enumerate(regions):
        text_preview = _region_text_preview(region, block_lookup)
        overlays.append(
            _build_overlay_payload(
                overlay_id=region.region_id,
                kind="region",
                page_index=region.page_index,
                raw_bbox=region.raw_bbox or region.bbox,
                normalized_bbox=region.normalized_bbox or normalize_bbox(region.bbox, page_width=page.width or 1.0, page_height=page.height or 1.0),
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=index,
                font_size=None,
                text_preview=text_preview,
                region_id=region.region_id,
                confidence=region.confidence,
                trace_id=region.trace_ids[0] if region.trace_ids else None,
            )
        )
    return overlays


def _build_reading_order_overlays(nodes: list[ReadingOrderNode], *, page: Page, viewport_width: float, viewport_height: float, zoom: float, source_pdf_id: str, block_lookup: dict[str, Block]) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for index, node in enumerate(nodes):
        block = block_lookup.get(node.block_id)
        raw_bbox = node.raw_bbox or node.bbox
        normalized_bbox = node.normalized_bbox or normalize_bbox(raw_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
        overlays.append(
            _build_overlay_payload(
                overlay_id=node.node_id,
                kind="reading-order",
                page_index=node.page_index,
                raw_bbox=raw_bbox,
                normalized_bbox=normalized_bbox,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=index,
                font_size=_block_font_size(block) if block else None,
                text_preview=_text_preview(block.text) if block else None,
                inferred_order=node.order_index,
                region_id=node.region_id,
                trace_id=node.trace_ids[0] if node.trace_ids else None,
                extra_metadata={
                    "owner": getattr(node, "owner", None),
                    "ownership_confidence": getattr(node, "ownership_confidence", None),
                    "ownership_reason": getattr(node, "ownership_reason", None),
                },
            )
        )
    return overlays


def _build_unknown_overlays(unknown_regions: list[UnknownRegion], *, page: Page, viewport_width: float, viewport_height: float, zoom: float, source_pdf_id: str) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for index, unknown in enumerate(unknown_regions):
        overlays.append(
            _build_overlay_payload(
                overlay_id=unknown.unknown_region_id,
                kind="unclassified",
                page_index=unknown.page_index,
                raw_bbox=unknown.raw_bbox or unknown.bbox,
                normalized_bbox=unknown.normalized_bbox or normalize_bbox(unknown.bbox, page_width=page.width or 1.0, page_height=page.height or 1.0),
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=index,
                font_size=None,
                text_preview=_text_preview(unknown.reason),
                trace_id=unknown.trace_ids[0] if unknown.trace_ids else None,
            )
        )
    return overlays


def _build_heading_overlays(headings: list[CandidateHeading], *, page: Page, viewport_width: float, viewport_height: float, zoom: float, source_pdf_id: str) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for heading in headings:
        if heading.page_index != page.page_index:
            continue
        raw_bbox = heading.raw_bbox or heading.bbox
        normalized_bbox = heading.normalized_bbox or normalize_bbox(raw_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
        overlays.append(
            _build_overlay_payload(
                overlay_id=heading.heading_id,
                kind="heading",
                page_index=heading.page_index,
                raw_bbox=raw_bbox,
                normalized_bbox=normalized_bbox,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=None,
                font_size=None,
                text_preview=heading.text,
                label=heading.text,
                confidence=heading.score,
                trace_id=heading.trace_ids[0] if heading.trace_ids else None,
            )
        )
    return overlays


def _build_section_overlays(
    sections: list[Section],
    *,
    page: Page,
    viewport_width: float,
    viewport_height: float,
    zoom: float,
    source_pdf_id: str,
    page_regions: dict[str, Region],
    page_unknowns: dict[str, UnknownRegion],
    all_regions: list[Region] | None = None,
    all_unknown_regions: list[UnknownRegion] | None = None,
    block_lookup: dict[str, Block] | None = None,
    ownership_assignments: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for section in sections:
        # If span indices are available, use them for deterministic ownership
        if section.start_region_index is not None and section.end_region_index is not None and all_regions is not None:
            aggregate_bbox = _compute_section_aggregate_bbox_from_span(
                section,
                start_index=section.start_region_index,
                end_index=section.end_region_index,
                all_regions=all_regions,
                all_unknown_regions=all_unknown_regions or [],
                page_index=page.page_index,
            )
        else:
            # Fallback to aggregating from region_ids
            aggregate_bbox = _compute_section_aggregate_bbox(section, page_regions=page_regions, page_unknowns=page_unknowns, page_index=page.page_index)

        # If still none, try to compute bbox from ownership assignments (owned reading-order nodes -> blocks)
        if aggregate_bbox is None and ownership_assignments and block_lookup:
            # collect block bboxes for nodes assigned to this section title on this page
            bboxes: list[BoundingBox] = []
            for assign in ownership_assignments:
                if assign.get("owner") != section.title:
                    continue
                block_id = assign.get("block_id")
                if not block_id:
                    continue
                block = block_lookup.get(block_id)
                if not block:
                    continue
                # only include blocks assigned to this page (assignment contains page_index)
                if assign.get("page_index") is not None and assign.get("page_index") != page.page_index:
                    continue
                raw_bbox_block = block.raw_bbox or block.bbox
                bboxes.append(raw_bbox_block)

            if bboxes:
                aggregate_bbox = BoundingBox(
                    x0=min(b.x0 for b in bboxes),
                    y0=min(b.y0 for b in bboxes),
                    x1=max(b.x1 for b in bboxes),
                    y1=max(b.y1 for b in bboxes),
                )

        if aggregate_bbox is None:
            continue
        normalized_bbox = normalize_bbox(aggregate_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
        child_count = len(section.subsections)
        region_count = len(section.region_ids)
        metadata = f"{section.title} ({region_count} regions, {child_count} groups)"
        overlays.append(
            _build_overlay_payload(
                overlay_id=section.section_id,
                kind="section",
                page_index=page.page_index,
                raw_bbox=aggregate_bbox,
                normalized_bbox=normalized_bbox,
                page=page,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                zoom=zoom,
                source_pdf_id=source_pdf_id,
                extraction_index=None,
                font_size=None,
                text_preview=metadata,
                label=section.title,
                confidence=section.confidence,
                trace_id=section.trace_ids[0] if section.trace_ids else None,
                extra_metadata={
                    "section_id": section.section_id,
                    "parent_section_id": section.parent_section_id,
                    "group_index": section.group_index,
                    "child_count": child_count,
                    "region_count": region_count,
                    "direct_region_ids": section.direct_region_ids,
                    "start_region_index": section.start_region_index,
                    "end_region_index": section.end_region_index,
                    "boundary_reason_codes": section.boundary_reason_codes,
                    "ownership_reason_codes": section.ownership_reason_codes,
                },
            )
        )
    return overlays


def _compute_section_aggregate_bbox(section: Section, *, page_regions: dict[str, Region], page_unknowns: dict[str, UnknownRegion], page_index: int) -> BoundingBox | None:
    bboxes: list[BoundingBox] = []
    for region_id in section.region_ids:
        region = page_regions.get(region_id)
        if region is not None and region.page_index == page_index:
            bboxes.append(region.bbox)
    for unknown_id in section.unknown_region_ids:
        unknown = page_unknowns.get(unknown_id)
        if unknown is not None and unknown.page_index == page_index:
            bboxes.append(unknown.bbox)
    if not bboxes:
        return None
    return BoundingBox(
        x0=min(bbox.x0 for bbox in bboxes),
        y0=min(bbox.y0 for bbox in bboxes),
        x1=max(bbox.x1 for bbox in bboxes),
        y1=max(bbox.y1 for bbox in bboxes),
    )


def _compute_section_aggregate_bbox_from_span(
    section: Section,
    *,
    start_index: int,
    end_index: int,
    all_regions: list[Region],
    all_unknown_regions: list[UnknownRegion],
    page_index: int,
) -> BoundingBox | None:
    """
    Compute bounding box for a section using deterministic span indices.
    
    Extracts ALL regions in the span [start_index, end_index) regardless of
    subsection grouping, ensuring continuous ownership and visual correctness.
    """
    bboxes: list[BoundingBox] = []
    
    # Collect all regions in the span
    for region in all_regions[start_index:end_index]:
        if region.page_index == page_index:
            bboxes.append(region.bbox)
    
    # Collect all unknown regions in the span
    for unknown in all_unknown_regions[start_index:end_index]:
        if unknown.page_index == page_index:
            bboxes.append(unknown.bbox)
    
    if not bboxes:
        return None
    
    return BoundingBox(
        x0=min(bbox.x0 for bbox in bboxes),
        y0=min(bbox.y0 for bbox in bboxes),
        x1=max(bbox.x1 for bbox in bboxes),
        y1=max(bbox.y1 for bbox in bboxes),
    )


def _build_overlay_payload(
    *,
    overlay_id: str,
    kind: str,
    page_index: int,
    raw_bbox: BoundingBox,
    normalized_bbox: BoundingBox,
    page: Page,
    viewport_width: float,
    viewport_height: float,
    zoom: float,
    source_pdf_id: str,
    extraction_index: int | None,
    font_size: float | None,
    text_preview: str | None,
    region_id: str | None = None,
    inferred_order: int | None = None,
    label: str | None = None,
    confidence: float | None = None,
    trace_id: str | None = None,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw_to_normalized = {
        "xScale": 1.0 / max(page.width or 1.0, 1.0),
        "yScale": 1.0 / max(page.height or 1.0, 1.0),
    }
    normalized_to_viewport = {
        "xScale": viewport_width,
        "yScale": viewport_height,
    }
    viewport_bbox = BoundingBox(
        x0=normalized_bbox.x0 * viewport_width,
        y0=normalized_bbox.y0 * viewport_height,
        x1=normalized_bbox.x1 * viewport_width,
        y1=normalized_bbox.y1 * viewport_height,
    )
    validation_issues = collect_bbox_geometry_issues(raw_bbox, page_width=page.width, page_height=page.height)
    validation_issues.extend(collect_bbox_geometry_issues(normalized_bbox, normalized=True))
    transforms = [
        {
            "stage": "raw_to_normalized",
            "inputBBox": _bbox_dict(raw_bbox),
            "outputBBox": _bbox_dict(normalized_bbox),
            "calculation": raw_to_normalized,
        },
        {
            "stage": "normalized_to_viewport",
            "inputBBox": _bbox_dict(normalized_bbox),
            "outputBBox": _bbox_dict(viewport_bbox),
            "calculation": normalized_to_viewport,
        },
    ]
    payload = {
        "id": overlay_id,
        "kind": kind,
        "pageIndex": page_index,
        "bbox": _bbox_dict(raw_bbox),
        "rawBBox": _bbox_dict(raw_bbox),
        "normalizedBBox": _bbox_dict(normalized_bbox),
        "viewportBBox": _bbox_dict(viewport_bbox),
        "pageWidth": page.width,
        "pageHeight": page.height,
        "viewportWidth": viewport_width,
        "viewportHeight": viewport_height,
        "zoom": zoom,
        "sourcePdfId": source_pdf_id,
        "extractionIndex": extraction_index,
        "fontSize": font_size,
        "textPreview": text_preview,
        "regionId": region_id,
        "inferredOrder": inferred_order,
        "label": label,
        "confidence": confidence,
        "trace": {"traceId": trace_id} if trace_id else None,
        "transformChain": transforms,
        "validationIssues": validation_issues,
    }
    if extra_metadata is not None:
        payload["metadata"] = extra_metadata
    return payload


def _geometry_metrics(widths: list[float], heights: list[float], x0s: list[float], y0s: list[float], *, total_region_count: int, page_count: int) -> dict[str, Any]:
    if not widths or not heights:
        return {
            "avgBBoxWidth": 0.0,
            "avgBBoxHeight": 0.0,
            "bboxVariance": 0.0,
            "coordinateSpread": {"x": 0.0, "y": 0.0},
            "regionDensity": 0.0,
            "suspiciousFlags": ["empty_geometry"],
        }

    width_mean = mean(widths)
    height_mean = mean(heights)
    width_var = pstdev(widths) ** 2 if len(widths) > 1 else 0.0
    height_var = pstdev(heights) ** 2 if len(heights) > 1 else 0.0
    spread_x = max(x0s) - min(x0s) if x0s else 0.0
    spread_y = max(y0s) - min(y0s) if y0s else 0.0
    suspicious: list[str] = []
    if width_var < 1e-6 and height_var < 1e-6:
        suspicious.append("collapsed_bbox_distribution")
    if len(set((round(width, 3), round(height, 3)) for width, height in zip(widths, heights))) <= 1 and len(widths) > 2:
        suspicious.append("repeated_bbox_pattern")
    return {
        "avgBBoxWidth": width_mean,
        "avgBBoxHeight": height_mean,
        "bboxVariance": (width_var + height_var) / 2.0,
        "bboxVarianceWidth": width_var,
        "bboxVarianceHeight": height_var,
        "coordinateSpread": {"x": spread_x, "y": spread_y},
        "regionDensity": total_region_count / max(page_count, 1),
        "suspiciousFlags": suspicious,
    }


def _histogram(values: list[float], bins: int = 10) -> dict[str, Any]:
    if not values:
        return {"bins": [], "counts": []}
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        return {"bins": [minimum], "counts": [len(values)]}
    step = (maximum - minimum) / bins
    edges = [minimum + (step * index) for index in range(bins + 1)]
    counts = [0 for _ in range(bins)]
    for value in values:
        index = min(int((value - minimum) / step), bins - 1)
        counts[index] += 1
    return {"bins": edges, "counts": counts}


def _block_lookup(document: Document) -> dict[str, Block]:
    lookup: dict[str, Block] = {}
    for page in document.pages:
        for block in page.blocks:
            lookup[block.block_id] = block
    return lookup


def _page_blocks(document: Document, page_index: int) -> list[Block]:
    for page in document.pages:
        if page.page_index == page_index:
            return list(page.blocks)
    return []


def _block_font_size(block: Block | None) -> float | None:
    if block is None:
        return None
    sizes = [span.font_size for line in block.lines for span in line.spans if span.font_size is not None]
    if not sizes:
        return None
    return float(mean(sizes))


def _text_preview(text: str | None, *, limit: int = 80) -> str | None:
    if not text:
        return None
    collapsed = " ".join(text.split())
    return collapsed[:limit]


def _region_text_preview(region: Region, block_lookup: dict[str, Block]) -> str | None:
    texts = [block_lookup[block_id].text for block_id in region.block_ids if block_id in block_lookup]
    if texts:
        return _text_preview(" ".join(texts))
    return None


def _bbox_dict(box: BoundingBox) -> dict[str, float]:
    return {"x0": box.x0, "y0": box.y0, "x1": box.x1, "y1": box.y1}


def _build_entry_interior_overlays(
    entries: list[Any],
    blocks: list[Block],
    page_block_indices: set[int],
    *,
    page: Page,
    viewport_width: float,
    viewport_height: float,
    zoom: float,
    source_pdf_id: str,
) -> list[dict[str, Any]]:
    overlays: list[dict[str, Any]] = []
    for entry in entries:
        interior = getattr(entry, "interior", None)
        if not interior:
            continue

        # 1. Metadata Cluster Overlay
        meta_indices = [idx for idx in getattr(interior, "metadata_block_indices", []) if idx in page_block_indices]
        if meta_indices:
            meta_blocks = [blocks[idx] for idx in meta_indices if idx < len(blocks)]
            bboxes = [b.raw_bbox or b.bbox for b in meta_blocks]
            agg_bbox = BoundingBox(
                x0=min(b.x0 for b in bboxes),
                y0=min(b.y0 for b in bboxes),
                x1=max(b.x1 for b in bboxes),
                y1=max(b.y1 for b in bboxes),
            )
            normalized_bbox = normalize_bbox(agg_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
            overlays.append(
                _build_overlay_payload(
                    overlay_id=f"{entry.entry_id}_interior_metadata",
                    kind="entry-interior",
                    page_index=page.page_index,
                    raw_bbox=agg_bbox,
                    normalized_bbox=normalized_bbox,
                    page=page,
                    viewport_width=viewport_width,
                    viewport_height=viewport_height,
                    zoom=zoom,
                    source_pdf_id=source_pdf_id,
                    extraction_index=None,
                    font_size=None,
                    text_preview=f"Metadata header cluster for entry: {getattr(entry, 'entry_type', '')}",
                    label="METADATA BLOCK",
                    confidence=getattr(entry, "overall_confidence", 0.9),
                    extra_metadata={
                        "entry_id": entry.entry_id,
                        "coherence_score": getattr(entry, "coherence_score", 0.0),
                        "coherence_signals": getattr(entry, "coherence_signals", {}),
                    }
                )
            )

        # 2. Bullet Groups Overlay
        for bg in getattr(interior, "bullet_groups", []):
            bg_indices = [idx for idx in getattr(bg, "block_indices", []) if idx in page_block_indices]
            if not bg_indices:
                continue
            bg_blocks = [blocks[idx] for idx in bg_indices if idx < len(blocks)]
            bboxes = [b.raw_bbox or b.bbox for b in bg_blocks]
            agg_bbox = BoundingBox(
                x0=min(b.x0 for b in bboxes),
                y0=min(b.y0 for b in bboxes),
                x1=max(b.x1 for b in bboxes),
                y1=max(b.y1 for b in bboxes),
            )
            normalized_bbox = normalize_bbox(agg_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
            overlays.append(
                _build_overlay_payload(
                    overlay_id=f"{bg.group_id}_interior_bg",
                    kind="entry-interior",
                    page_index=page.page_index,
                    raw_bbox=agg_bbox,
                    normalized_bbox=normalized_bbox,
                    page=page,
                    viewport_width=viewport_width,
                    viewport_height=viewport_height,
                    zoom=zoom,
                    source_pdf_id=source_pdf_id,
                    extraction_index=None,
                    font_size=None,
                    text_preview=f"Bullet list with {bg.block_count} items. Indent level: {bg.indentation_level:.1f}",
                    label=f"BULLET LIST ({getattr(bg, 'bullet_type', '')})",
                    confidence=getattr(bg, "confidence", 0.8),
                    extra_metadata={
                        "entry_id": entry.entry_id,
                        "group_id": bg.group_id,
                        "indentation_consistency": getattr(bg, "indentation_consistency", 1.0),
                        "typography_consistency": getattr(bg, "typography_consistency", 1.0),
                    }
                )
            )

        # 3. Paragraph Groups Overlay
        for pg in getattr(interior, "paragraph_groups", []):
            pg_indices = [idx for idx in getattr(pg, "block_indices", []) if idx in page_block_indices]
            if not pg_indices:
                continue
            pg_blocks = [blocks[idx] for idx in pg_indices if idx < len(blocks)]
            bboxes = [b.raw_bbox or b.bbox for b in pg_blocks]
            agg_bbox = BoundingBox(
                x0=min(b.x0 for b in bboxes),
                y0=min(b.y0 for b in bboxes),
                x1=max(b.x1 for b in bboxes),
                y1=max(b.y1 for b in bboxes),
            )
            normalized_bbox = normalize_bbox(agg_bbox, page_width=page.width or 1.0, page_height=page.height or 1.0)
            overlays.append(
                _build_overlay_payload(
                    overlay_id=f"{pg.group_id}_interior_pg",
                    kind="entry-interior",
                    page_index=page.page_index,
                    raw_bbox=agg_bbox,
                    normalized_bbox=normalized_bbox,
                    page=page,
                    viewport_width=viewport_width,
                    viewport_height=viewport_height,
                    zoom=zoom,
                    source_pdf_id=source_pdf_id,
                    extraction_index=None,
                    font_size=None,
                    text_preview=f"Paragraph body description. Total chars: {pg.total_char_count}",
                    label=f"PARAGRAPH ({getattr(pg, 'position', '')})",
                    confidence=getattr(pg, "confidence", 0.8),
                    extra_metadata={
                        "entry_id": entry.entry_id,
                        "group_id": pg.group_id,
                        "typography_consistency": getattr(pg, "typography_consistency", 1.0),
                    }
                )
            )

    return overlays
