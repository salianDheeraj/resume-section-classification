from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from backend.core.pipeline import PipelineContext
from backend.core.sections.base import SectionBuilder
from backend.core.sections.artifacts import save_sections_artifact
from backend.models import CandidateHeading, Document, ParseTrace, Region, Section, UnknownRegion
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SectionSegment:
    kind: str
    page_index: int
    start_order: int
    end_order: int
    region_id: str | None = None
    unknown_region_id: str | None = None


@dataclass(slots=True)
class SectionReconstructionResult:
    sections: list[Section]
    page_debug: list[dict[str, Any]]
    unclassified_reason_codes: list[str]


@dataclass(slots=True)
class SectionReconstructionStage(SectionBuilder):
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        result = reconstruct_sections(document)
        reconstructed = document.model_copy(deep=True)
        reconstructed.sections = result.sections
        reconstructed.metadata = dict(reconstructed.metadata)
        reconstructed.metadata["sections"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "section_count": len(result.sections),
            "pages": result.page_debug,
            "unclassified_reason_codes": result.unclassified_reason_codes,
        }
        reconstructed.traces.append(
            ParseTrace(
                document_id=reconstructed.document_id,
                stage="sections",
                event="sections_reconstructed",
                created_at=datetime.now(timezone.utc),
                details={
                    "section_count": len(result.sections),
                    "unclassified_reason_codes": result.unclassified_reason_codes,
                },
            )
        )
        LOGGER.debug("sections reconstructed document=%s sections=%s", reconstructed.document_id, len(result.sections))
        if self.store is not None:
            save_sections_artifact(self.store, reconstructed)
        return reconstructed


def reconstruct_sections(document: Document) -> SectionReconstructionResult:
    block_order = _block_order(document)
    segments = _ordered_segments(document, block_order)
    if not segments:
        return SectionReconstructionResult(
            sections=[_build_unclassified_section([])],
            page_debug=[{"section_count": 1, "strategy": "empty"}],
            unclassified_reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        )

    heading_anchors = _heading_anchors(document, segments, block_order)
    if not heading_anchors:
        return SectionReconstructionResult(
            sections=[_build_unclassified_section(segments)],
            page_debug=[{"section_count": 1, "strategy": "unclassified"}],
            unclassified_reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        )

    sections: list[Section] = []
    unclassified_reason_codes: list[str] = []
    page_debug: list[dict[str, Any]] = []

    first_anchor_index = heading_anchors[0]["segment_index"]
    if first_anchor_index > 0:
        leading = segments[:first_anchor_index]
        sections.append(_build_unclassified_section(leading))
        unclassified_reason_codes.append("UNCLASSIFIED_LOW_CONFIDENCE")

    for anchor_index, anchor in enumerate(heading_anchors):
        start_index = anchor["segment_index"]
        end_index = heading_anchors[anchor_index + 1]["segment_index"] if anchor_index + 1 < len(heading_anchors) else len(segments)
        section_segments = segments[start_index:end_index]
        if not section_segments:
            continue
        sections.append(_build_heading_section(anchor["heading"], section_segments, block_order))

    if not sections:
        sections = [_build_unclassified_section(segments)]
        unclassified_reason_codes.append("UNCLASSIFIED_LOW_CONFIDENCE")

    for order_index, section in enumerate(sections):
        section.order_index = order_index

    page_debug.append(
        {
            "section_count": len(sections),
            "heading_count": len(heading_anchors),
            "segment_count": len(segments),
            "unclassified_reason_codes": unclassified_reason_codes,
        }
    )
    return SectionReconstructionResult(sections=sections, page_debug=page_debug, unclassified_reason_codes=unclassified_reason_codes)


def _heading_anchors(document: Document, segments: list[SectionSegment], block_order: dict[str, int]) -> list[dict[str, Any]]:
    region_segment_index = {segment.region_id: index for index, segment in enumerate(segments) if segment.region_id is not None}
    block_to_region_id = _block_to_region_id(document)
    anchors: dict[int, CandidateHeading] = {}

    for heading in sorted(document.candidate_headings, key=lambda item: (item.page_index, block_order.get(item.source_node_id or "", 10**9), item.heading_id)):
        if heading.score < 0.75:
            continue
        region_id = heading.region_id or block_to_region_id.get(heading.source_node_id or "")
        segment_index = region_segment_index.get(region_id or "")
        if segment_index is None:
            continue
        previous = anchors.get(segment_index)
        if previous is None or heading.score > previous.score:
            anchors[segment_index] = heading

    return [
        {"segment_index": segment_index, "heading": anchors[segment_index]}
        for segment_index in sorted(anchors)
    ]


def _build_heading_section(heading: CandidateHeading, section_segments: list[SectionSegment], block_order: dict[str, int]) -> Section:
    region_ids = [segment.region_id for segment in section_segments if segment.region_id is not None]
    unknown_region_ids = [segment.unknown_region_id for segment in section_segments if segment.unknown_region_id is not None]
    start_page = min(segment.page_index for segment in section_segments)
    end_page = max(segment.page_index for segment in section_segments)
    confidence = _section_confidence(heading.score, len(region_ids), len(unknown_region_ids))
    return Section(
        title=heading.text,
        start_page=start_page,
        end_page=end_page,
        confidence=confidence,
        reason_codes=list(dict.fromkeys(heading.reason_codes or ["EXACT_MATCH"])),
        heading_candidate_id=heading.heading_id,
        region_ids=region_ids,
        unknown_region_ids=unknown_region_ids,
        trace_ids=list(heading.trace_ids),
    )


def _build_unclassified_section(section_segments: list[SectionSegment]) -> Section:
    if not section_segments:
        return Section(
            title="Unclassified",
            start_page=0,
            end_page=0,
            confidence=0.1,
            reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        )
    region_ids = [segment.region_id for segment in section_segments if segment.kind == "region" and segment.region_id is not None]
    unknown_region_ids = [segment.unknown_region_id for segment in section_segments if segment.kind == "unknown" and segment.unknown_region_id is not None]
    return Section(
        title="Unclassified",
        start_page=min(segment.page_index for segment in section_segments),
        end_page=max(segment.page_index for segment in section_segments),
        confidence=0.1,
        reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        region_ids=region_ids,
        unknown_region_ids=unknown_region_ids,
    )


def _section_confidence(heading_score: float, region_count: int, unknown_count: int) -> float:
    coverage_bonus = min(region_count * 0.03, 0.12)
    penalty = min(unknown_count * 0.02, 0.08)
    return round(min(max(heading_score * 0.92 + coverage_bonus - penalty, 0.0), 1.0), 4)


def _ordered_segments(document: Document, block_order: dict[str, int]) -> list[SectionSegment]:
    segments: list[SectionSegment] = []
    for region in document.regions:
        start_order, end_order = _region_order_bounds(region, block_order)
        segments.append(
            SectionSegment(
                kind="region",
                page_index=region.page_index,
                start_order=start_order,
                end_order=end_order,
                region_id=region.region_id,
            )
        )
    for unknown_region in document.unknown_regions:
        start_order, end_order = _unknown_order_bounds(unknown_region, block_order)
        segments.append(
            SectionSegment(
                kind="unknown",
                page_index=unknown_region.page_index,
                start_order=start_order,
                end_order=end_order,
                unknown_region_id=unknown_region.unknown_region_id,
            )
        )
    segments.sort(key=lambda item: (item.start_order, item.end_order, 0 if item.kind == "region" else 1, item.region_id or item.unknown_region_id or ""))
    return segments


def _region_order_bounds(region: Region, block_order: dict[str, int]) -> tuple[int, int]:
    positions = [block_order.get(block_id, 10**9) for block_id in region.block_ids]
    if not positions:
        return 10**9, 10**9
    return min(positions), max(positions)


def _unknown_order_bounds(unknown_region: UnknownRegion, block_order: dict[str, int]) -> tuple[int, int]:
    positions = [block_order.get(block_id, 10**9) for block_id in unknown_region.block_ids]
    if not positions:
        return 10**9, 10**9
    return min(positions), max(positions)


def _block_order(document: Document) -> dict[str, int]:
    order: dict[str, int] = {}
    if document.reading_order_nodes:
        for node in sorted(document.reading_order_nodes, key=lambda item: item.order_index):
            order[node.block_id] = node.order_index
        return order
    index = 0
    for page in document.pages:
        for block in sorted(page.blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index)):
            order[block.block_id] = index
            index += 1
    return order


def _block_to_region_id(document: Document) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for region in document.regions:
        for block_id in region.block_ids:
            lookup[block_id] = region.region_id
    return lookup