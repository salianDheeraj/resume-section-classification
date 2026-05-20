from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.headings.pipeline import is_strong_section_anchor
from backend.core.pipeline import PipelineContext
from backend.core.sections.base import SectionBuilder
from backend.core.sections.artifacts import save_sections_artifact
from backend.core.sections.candidates import SectionCandidate, SectionCandidateResolver

from backend.models import BoundingBox, Block, CandidateHeading, Document, ParseTrace, Region, Section, UnknownRegion, SectionType
from backend.storage.artifacts import ArtifactStore
from backend.core.validation import ValidationMode, FailureTaxonomy, assert_invariant

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SectionSegment:
    kind: str
    page_index: int
    start_order: int
    end_order: int
    bbox: BoundingBox
    confidence: float | None = None
    region_id: str | None = None
    unknown_region_id: str | None = None
    trace_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SectionReconstructionResult:
    sections: list[Section]
    page_debug: list[dict[str, Any]]
    unclassified_reason_codes: list[str]


@dataclass(slots=True)
class SectionReconstructionStage(SectionBuilder):
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        result = reconstruct_sections(document, context)
        reconstructed = document.model_copy(deep=True)
        reconstructed.sections = result.sections
        reconstructed.metadata = dict(reconstructed.metadata)
        reconstructed.metadata["sections"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "section_count": len(result.sections),
            "pages": result.page_debug,
            "ownership_trace": result.page_debug,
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


def reconstruct_sections(document: Document, context: PipelineContext | None = None) -> SectionReconstructionResult:
    if context is None:
        from pathlib import Path
        context = PipelineContext(run_id="test", parser_version="test", storage_root=Path("."))
    block_order = _block_order(document)
    segments: list[SectionSegment] = []
    # Prefer ownership-driven reconstruction when ownership assignments are available
    ownership_assignments = document.metadata.get("ownership", {}).get("assignments") if document.metadata else None
    if ownership_assignments:
        # map heading titles to candidate headings for section type assignment
        heading_map = {h.text: h for h in document.candidate_headings}
        # lookup reading-order nodes so we can collect region memberships for ownership spans
        node_lookup = {n.node_id: n for n in document.reading_order_nodes}
        block_to_node = {n.block_id: n for n in document.reading_order_nodes}
        block_to_region_id = _block_to_region_id(document)
        # Build sections by scanning ownership assignments in order_index
        sections: list[Section] = []
        current_owner: str | None = None
        current_group: list[dict[str, Any]] = []
        for assign in sorted(ownership_assignments, key=lambda a: a.get("order_index", 0)):
            owner = assign.get("owner")
            if owner != current_owner:
                # flush previous
                if current_group and current_owner is not None:
                    pages = [g.get("page_index") for g in current_group if g.get("page_index") is not None]
                    start_page = min(pages) if pages else 0
                    end_page = max(pages) if pages else 0
                    confidence = float(max((g.get("confidence") or 0.0) for g in current_group)) if current_group else 0.0
                    # determine section_type from heading_map when available
                    sec_type = SectionType.UNKNOWN
                    if current_owner in heading_map:
                        sec_type = heading_map[current_owner].section_type

                    # collect region ids from assigned reading-order nodes (try node_id then block_id)
                    region_ids = []
                    for g in current_group:
                        node_id = g.get("node_id")
                        node = node_lookup.get(node_id) if node_id else None
                        if node is None:
                            block_id = g.get("block_id")
                            node = block_to_node.get(block_id) if block_id else None
                        region_id = getattr(node, "region_id", None) if node is not None else None
                        if region_id is None:
                            block_id = g.get("block_id")
                            region_id = block_to_region_id.get(block_id) if block_id else None
                        if region_id:
                            region_ids.append(region_id)
                    region_ids = list(dict.fromkeys(region_ids))

                    section = Section(
                        title=current_owner,
                        section_type=sec_type,
                        start_page=start_page,
                        end_page=end_page,
                        confidence=confidence,
                        reason_codes=["OWNERSHIP_SPAN"],
                        direct_region_ids=region_ids,
                        direct_unknown_region_ids=[],
                        region_ids=region_ids,
                        unknown_region_ids=[],
                        subsections=[],
                        boundary_reason_codes=["OWNERSHIP_BOUNDARY"],
                        ownership_reason_codes=["OWNERSHIP_SPAN"],
                    )
                    sections.append(section)
                current_owner = owner
                current_group = []
            current_group.append(assign)

        # flush last
        if current_group and current_owner is not None:
            pages = [g.get("page_index") for g in current_group if g.get("page_index") is not None]
            start_page = min(pages) if pages else 0
            end_page = max(pages) if pages else 0
            confidence = float(max((g.get("confidence") or 0.0) for g in current_group)) if current_group else 0.0
            # determine section_type from heading_map when available
            sec_type = SectionType.UNKNOWN
            if current_owner in heading_map:
                sec_type = heading_map[current_owner].section_type

            # collect region ids from assigned reading-order nodes for final flush
            region_ids = []
            for g in current_group:
                node_id = g.get("node_id")
                node = node_lookup.get(node_id) if node_id else None
                if node is None:
                    block_id = g.get("block_id")
                    node = block_to_node.get(block_id) if block_id else None
                region_id = getattr(node, "region_id", None) if node is not None else None
                if region_id is None:
                    block_id = g.get("block_id")
                    region_id = block_to_region_id.get(block_id) if block_id else None
                if region_id:
                    region_ids.append(region_id)
            region_ids = list(dict.fromkeys(region_ids))

            section = Section(
                title=current_owner,
                section_type=sec_type,
                start_page=start_page,
                end_page=end_page,
                confidence=confidence,
                reason_codes=["OWNERSHIP_SPAN"],
                direct_region_ids=region_ids,
                direct_unknown_region_ids=[],
                region_ids=region_ids,
                unknown_region_ids=[],
                subsections=[],
                boundary_reason_codes=["OWNERSHIP_BOUNDARY"],
                ownership_reason_codes=["OWNERSHIP_SPAN"],
            )
            sections.append(section)

    else:
        segments = _ordered_segments(document, block_order)

    # if ownership-handled path produced sections, return early
    if ownership_assignments and sections:
        page_lookup = {page.page_index: page for page in document.pages}
        return SectionReconstructionResult(sections=sections, page_debug=[{"section_count": len(sections), "strategy": "ownership-driven", "child_section_count": 0}], unclassified_reason_codes=[])

    if ownership_assignments and not sections:
        segments = _ordered_segments(document, block_order)
    
    page_lookup = {page.page_index: page for page in document.pages}
    heading_by_region_id = {heading.region_id: heading for heading in document.candidate_headings if heading.region_id is not None}
    if not segments:
        return SectionReconstructionResult(
            sections=[_build_unclassified_section([], page_lookup=page_lookup, heading_by_region_id=heading_by_region_id)],
            page_debug=[{"section_count": 1, "strategy": "empty", "child_section_count": 0}],
            unclassified_reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        )

    heading_anchors = _heading_anchors(document, segments, block_order)
    if not heading_anchors:
        return SectionReconstructionResult(
            sections=[_build_unclassified_section(segments, page_lookup=page_lookup, heading_by_region_id=heading_by_region_id)],
            page_debug=[{"section_count": 1, "strategy": "unclassified", "child_section_count": 1 if segments else 0}],
            unclassified_reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        )

    candidates: list[SectionCandidate] = []
    
    first_anchor_index = heading_anchors[0]["segment_index"] if heading_anchors else len(segments)
    if first_anchor_index > 0:
        leading_region_ids = [seg.region_id for seg in segments[:first_anchor_index] if seg.region_id is not None]
        candidates.append(
            SectionCandidate(
                candidate_id="cand_unclass_lead",
                heading_candidate_id=None,
                title="Unclassified",
                section_type=SectionType.UNKNOWN,
                confidence=0.1,
                region_ids=leading_region_ids,
                start_region_index=0,
                end_region_index=first_anchor_index,
                reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
                ambiguity_markers=[]
            )
        )
        
    for anchor_index, anchor in enumerate(heading_anchors):
        heading = anchor["heading"]
        start_index = anchor["segment_index"]
        end_index = _compute_section_end(anchor_index, heading_anchors, segments)
        span_region_ids = [seg.region_id for seg in segments[start_index:end_index] if seg.region_id is not None]
        span_unknown_region_ids = [seg.unknown_region_id for seg in segments[start_index:end_index] if seg.unknown_region_id is not None]
        confidence = _section_confidence(heading.score, len(span_region_ids), len(span_unknown_region_ids))
        
        candidates.append(
            SectionCandidate(
                candidate_id=f"cand_{heading.heading_id}",
                heading_candidate_id=heading.heading_id,
                title=heading.text,
                section_type=heading.section_type,
                confidence=confidence,
                region_ids=span_region_ids,
                start_region_index=start_index,
                end_region_index=end_index,
                reason_codes=list(dict.fromkeys((heading.reason_codes or ["EXACT_MATCH"]) + ["HIERARCHICAL_CONTAINER"])),
                ambiguity_markers=[]
            )
        )
        
    resolved_candidates = SectionCandidateResolver().resolve(candidates)
    
    sections: list[Section] = []
    unclassified_reason_codes: list[str] = []
    page_debug: list[dict[str, Any]] = []
    
    for cand in resolved_candidates:
        if cand.heading_candidate_id is None:
            section_segments = segments[cand.start_region_index:cand.end_region_index]
            sections.append(
                _build_unclassified_section(
                    section_segments,
                    start_region_index=cand.start_region_index,
                    end_region_index=cand.end_region_index,
                    all_segments=segments,
                    page_lookup=page_lookup,
                    heading_by_region_id=heading_by_region_id,
                )
            )
            unclassified_reason_codes.append("UNCLASSIFIED_LOW_CONFIDENCE")
        else:
            heading = next(h["heading"] for h in heading_anchors if h["heading"].heading_id == cand.heading_candidate_id)
            section_segments = segments[cand.start_region_index:cand.end_region_index]
            sections.append(
                _build_heading_section(
                    heading,
                    section_segments,
                    block_order,
                    start_region_index=cand.start_region_index,
                    end_region_index=cand.end_region_index,
                    all_segments=segments,
                    page_lookup=page_lookup,
                    heading_by_region_id=heading_by_region_id,
                )
            )

    for order_index, section in enumerate(sections):
        section.order_index = order_index


    # Validate section ownership spans
    validation_issues = _validate_section_ownership_spans(sections, segments, context)
    if validation_issues:
        LOGGER.debug("section ownership validation issues: %s", validation_issues)

    page_debug.append(
        {
            "section_count": len(sections),
            "heading_count": len(heading_anchors),
            "segment_count": len(segments),
            "child_section_count": sum(len(section.subsections) for section in sections),
            "unclassified_reason_codes": unclassified_reason_codes,
            "ownership_validation_issues": validation_issues,
            "top_level_sections": [
                {
                    "title": section.title,
                    "section_type": section.section_type.value,
                    "start_page": section.start_page,
                    "end_page": section.end_page,
                    "start_region_index": section.start_region_index,
                    "end_region_index": section.end_region_index,
                    "direct_region_count": len(section.direct_region_ids),
                    "direct_unknown_count": len(section.direct_unknown_region_ids),
                    "total_region_count": len(section.region_ids),
                    "total_unknown_count": len(section.unknown_region_ids),
                    "boundary_reason_codes": section.boundary_reason_codes,
                    "ownership_reason_codes": section.ownership_reason_codes,
                    "child_section_count": len(section.subsections),
                }
                for section in sections
            ],
        }
    )
    return SectionReconstructionResult(sections=sections, page_debug=page_debug, unclassified_reason_codes=unclassified_reason_codes)


def _heading_anchors(document: Document, segments: list[SectionSegment], block_order: dict[str, int]) -> list[dict[str, Any]]:
    region_segment_index = {segment.region_id: index for index, segment in enumerate(segments) if segment.region_id is not None}
    block_to_region_id = _block_to_region_id(document)
    block_lookup = {block.block_id: block for page in document.pages for block in page.blocks}
    anchors: dict[int, CandidateHeading] = {}

    for heading in sorted(document.candidate_headings, key=lambda item: (item.page_index, block_order.get(item.source_node_id or "", 10**9), item.heading_id)):
        # Use strong anchor detection for root section qualification
        block = block_lookup.get(heading.source_node_id or "")
        page = next((p for p in document.pages if p.page_index == heading.page_index), None)
        
        if not is_strong_section_anchor(heading, block, page):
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


def _compute_section_end(anchor_index: int, heading_anchors: list[dict[str, Any]], segments: list[SectionSegment]) -> int:
    """
    Determine where a section ends.
    
    A section ends at:
    - The segment index of the next strong heading anchor, OR
    - The end of the segments list (if last section)
    
    This ensures deterministic, non-overlapping section boundaries.
    """
    if anchor_index + 1 < len(heading_anchors):
        return heading_anchors[anchor_index + 1]["segment_index"]
    return len(segments)


def _compute_owned_region_ids(
    segments: list[SectionSegment],
    start_index: int,
    end_index: int,
) -> tuple[list[str], list[str]]:
    """
    Extract all region IDs from a span of segments.
    
    This ensures deterministic ownership: a section owns ALL regions
    between its start and end indices, regardless of subsection grouping.
    
    Returns: (region_ids, unknown_region_ids)
    """
    region_ids: list[str] = []
    unknown_region_ids: list[str] = []
    
    for segment in segments[start_index:end_index]:
        if segment.region_id is not None:
            region_ids.append(segment.region_id)
        if segment.unknown_region_id is not None:
            unknown_region_ids.append(segment.unknown_region_id)
    
    return region_ids, unknown_region_ids


def _validate_section_ownership_spans(sections: list[Section], segments: list[SectionSegment], context: PipelineContext) -> list[str]:
    """
    Validate that section ownership spans are consistent and non-overlapping.
    
    Checks:
    - No overlapping top-level section spans
    - No gaps between consecutive sections (all segments accounted for)
    - No cross-section ownership (regions belong to exactly one section)
    
    Returns list of validation issues (empty if valid).
    """
    issues: list[str] = []
    
    # Build a map of which section owns each segment index
    segment_ownership: dict[int, str] = {}
    
    for section in sections:
        if section.start_region_index is None or section.end_region_index is None:
            continue
        
        for idx in range(section.start_region_index, section.end_region_index):
            if idx in segment_ownership:
                issue_msg = f"Segment {idx} owned by both '{segment_ownership[idx]}' and '{section.title}'"
                issues.append(issue_msg)
                assert_invariant(
                    False,
                    context.validation_mode,
                    FailureTaxonomy.BOUNDARY_FALSE_POSITIVE,
                    "sections",
                    issue_msg,
                    affected_ids=[],
                    violations_record=context.violations,
                )
            segment_ownership[idx] = section.title
    
    # Check for coverage gaps (unowned segments between sections)
    owned_indices = sorted(segment_ownership.keys())
    if owned_indices:
        # Check starting gap
        if owned_indices[0] > 0:
            issue_msg = f"Segments 0-{owned_indices[0]-1} are unowned"
            issues.append(issue_msg)
            assert_invariant(
                False,
                context.validation_mode,
                FailureTaxonomy.SPAN_PROVENANCE_LOSS,
                "sections",
                issue_msg,
                affected_ids=[],
                violations_record=context.violations,
            )
        
        # Check gaps between sections
        for i in range(len(owned_indices) - 1):
            if owned_indices[i + 1] - owned_indices[i] > 1:
                gap_start = owned_indices[i] + 1
                gap_end = owned_indices[i + 1] - 1
                issue_msg = f"Gap: segments {gap_start}-{gap_end} are unowned"
                issues.append(issue_msg)
                assert_invariant(
                    False,
                    context.validation_mode,
                    FailureTaxonomy.SPAN_PROVENANCE_LOSS,
                    "sections",
                    issue_msg,
                    affected_ids=[],
                    violations_record=context.violations,
                )
    
    return issues


def _build_heading_section(
    heading: CandidateHeading,
    section_segments: list[SectionSegment],
    block_order: dict[str, int],
    *,
    start_region_index: int,
    end_region_index: int,
    all_segments: list[SectionSegment],
    page_lookup: dict[int, Any],
    heading_by_region_id: dict[str, CandidateHeading],
) -> Section:
    heading_segment = section_segments[0] if section_segments else None
    content_segments = section_segments[1:] if heading_segment is not None else section_segments
    child_sections = _build_child_sections(
        content_segments,
        block_order=block_order,
        page_lookup=page_lookup,
        heading_by_region_id=heading_by_region_id,
        parent_title=heading.text,
    )
    direct_region_ids = [heading_segment.region_id] if heading_segment is not None and heading_segment.region_id is not None else []
    direct_unknown_region_ids: list[str] = []
    
    # Compute owned regions from the deterministic span
    span_region_ids, span_unknown_region_ids = _compute_owned_region_ids(all_segments, start_region_index, end_region_index)
    
    start_page = min([heading.page_index] + [segment.page_index for segment in content_segments])
    end_page = max([heading.page_index] + [segment.page_index for segment in content_segments])
    confidence = _section_confidence(heading.score, len(span_region_ids), len(span_unknown_region_ids))
    section = Section(
        title=heading.text,
        section_type=heading.section_type,
        start_page=start_page,
        end_page=end_page,
        confidence=confidence,
        reason_codes=list(dict.fromkeys((heading.reason_codes or ["EXACT_MATCH"]) + ["HIERARCHICAL_CONTAINER"])),
        heading_candidate_id=heading.heading_id,
        start_region_index=start_region_index,
        end_region_index=end_region_index,
        direct_region_ids=direct_region_ids,
        direct_unknown_region_ids=direct_unknown_region_ids,
        region_ids=span_region_ids,
        unknown_region_ids=span_unknown_region_ids,
        subsections=child_sections,
        boundary_reason_codes=["HEADING_OWNERSHIP"],
        ownership_reason_codes=list(dict.fromkeys(heading.reason_codes or ["EXACT_MATCH"])),
        trace_ids=list(heading.trace_ids),
    )
    _link_child_sections(section)
    return section


def _build_unclassified_section(
    section_segments: list[SectionSegment],
    *,
    start_region_index: int = 0,
    end_region_index: int = 0,
    all_segments: list[SectionSegment] | None = None,
    page_lookup: dict[int, Any],
    heading_by_region_id: dict[str, CandidateHeading],
) -> Section:
    if not section_segments:
        return Section(
            title="Unclassified",
            start_page=0,
            end_page=0,
            confidence=0.1,
            reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
            ownership_reason_codes=["NO_HEADING_OWNERSHIP"],
        )

    child_sections = _build_child_sections(
        section_segments,
        block_order={},
        page_lookup=page_lookup,
        heading_by_region_id=heading_by_region_id,
        parent_title="Unclassified",
    )
    
    # Use span-based ownership if indices provided, otherwise aggregate
    if all_segments is not None and end_region_index > start_region_index:
        region_ids, unknown_region_ids = _compute_owned_region_ids(all_segments, start_region_index, end_region_index)
    else:
        region_ids, unknown_region_ids = _aggregate_section_ids([], [], child_sections)
    
    section = Section(
        title="Unclassified",
        start_page=min(segment.page_index for segment in section_segments),
        end_page=max(segment.page_index for segment in section_segments),
        confidence=0.1,
        reason_codes=["UNCLASSIFIED_LOW_CONFIDENCE"],
        start_region_index=start_region_index if end_region_index > start_region_index else None,
        end_region_index=end_region_index if end_region_index > start_region_index else None,
        direct_region_ids=[],
        direct_unknown_region_ids=[],
        region_ids=region_ids,
        unknown_region_ids=unknown_region_ids,
        subsections=child_sections,
        boundary_reason_codes=["STRUCTURAL_AGGREGATION"],
        ownership_reason_codes=["NO_HEADING_OWNERSHIP"],
    )
    _link_child_sections(section)
    return section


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
                bbox=region.bbox.model_copy(deep=True),
                confidence=region.confidence,
                region_id=region.region_id,
                trace_ids=list(region.trace_ids),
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
                bbox=unknown_region.bbox.model_copy(deep=True),
                unknown_region_id=unknown_region.unknown_region_id,
                trace_ids=list(unknown_region.trace_ids),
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


def _build_child_sections(
    section_segments: list[SectionSegment],
    *,
    block_order: dict[str, int],
    page_lookup: dict[int, Any],
    heading_by_region_id: dict[str, CandidateHeading],
    parent_title: str,
) -> list[Section]:
    if not section_segments:
        return []

    groups = _partition_section_groups(
        section_segments,
        page_lookup=page_lookup,
        heading_by_region_id=heading_by_region_id,
    )
    child_sections: list[Section] = []
    for group_index, group in enumerate(groups):
        child_sections.append(
            _build_child_section(
                group["segments"],
                group_index=group_index,
                parent_title=parent_title,
                group_reason_codes=group["reason_codes"],
                block_order=block_order,
                page_lookup=page_lookup,
                heading_by_region_id=heading_by_region_id,
            )
        )
    return child_sections


def _build_child_section(
    section_segments: list[SectionSegment],
    *,
    group_index: int,
    parent_title: str,
    group_reason_codes: list[str],
    block_order: dict[str, int],
    page_lookup: dict[int, Any],
    heading_by_region_id: dict[str, CandidateHeading],
) -> Section:
    direct_region_ids = [segment.region_id for segment in section_segments if segment.region_id is not None]
    direct_unknown_region_ids = [segment.unknown_region_id for segment in section_segments if segment.unknown_region_id is not None]
    group_heading = _group_heading(section_segments, heading_by_region_id)
    title = group_heading.text if group_heading is not None else f"{parent_title} subsection {group_index + 1}"
    start_page = min(segment.page_index for segment in section_segments)
    end_page = max(segment.page_index for segment in section_segments)
    confidence = _group_confidence(section_segments, page_lookup=page_lookup)
    section = Section(
        title=title,
        start_page=start_page,
        end_page=end_page,
        confidence=confidence,
        reason_codes=list(dict.fromkeys((group_heading.reason_codes if group_heading is not None else ["STRUCTURAL_GROUP"]) + group_reason_codes)),
        heading_candidate_id=group_heading.heading_id if group_heading is not None else None,
        group_index=group_index,
        direct_region_ids=direct_region_ids,
        direct_unknown_region_ids=direct_unknown_region_ids,
        region_ids=list(direct_region_ids),
        unknown_region_ids=list(direct_unknown_region_ids),
        subsections=[],
        boundary_reason_codes=list(group_reason_codes),
        ownership_reason_codes=list(dict.fromkeys((group_heading.reason_codes if group_heading is not None else ["STRUCTURAL_GROUP"]) + ["STRUCTURAL_ATTACHMENT"])),
    )
    section.region_ids, section.unknown_region_ids = _aggregate_section_ids(section.direct_region_ids, section.direct_unknown_region_ids, section.subsections)
    return section


def _partition_section_groups(
    section_segments: list[SectionSegment],
    *,
    page_lookup: dict[int, Any],
    heading_by_region_id: dict[str, CandidateHeading],
) -> list[dict[str, Any]]:
    if not section_segments:
        return []

    groups: list[dict[str, Any]] = []
    current_segments: list[SectionSegment] = [section_segments[0]]
    current_reason_codes: list[str] = []

    for previous, current in zip(section_segments, section_segments[1:]):
        if _is_heading_boundary(current, heading_by_region_id):
            groups.append({"segments": current_segments, "reason_codes": list(dict.fromkeys(current_reason_codes + ["CONTINUITY_CLUSTER"]))})
            current_segments = [current]
            current_reason_codes = ["HEADING_BOUNDARY"]
            continue

        gap = _section_vertical_gap(previous, current, page_lookup=page_lookup)
        gap_limit = _adaptive_gap_limit(previous, current, page_lookup=page_lookup)
        if previous.page_index == current.page_index and gap > gap_limit:
            groups.append({"segments": current_segments, "reason_codes": list(dict.fromkeys(current_reason_codes + [f"vertical_gap={round(gap, 2)}", f"gap_limit={round(gap_limit, 2)}", "CONTINUITY_BREAK"]))})
            current_segments = [current]
            current_reason_codes = ["STRUCTURAL_GAP_BREAK"]
            continue

        score, reason_codes = _segment_continuity_score(previous, current, page_lookup=page_lookup)
        if score < 0.58:
            groups.append({"segments": current_segments, "reason_codes": list(dict.fromkeys(current_reason_codes + reason_codes + ["CONTINUITY_BREAK"]))})
            current_segments = [current]
            current_reason_codes = ["STRUCTURAL_CONTINUITY_BREAK"]
        else:
            current_segments.append(current)
            current_reason_codes = list(dict.fromkeys(current_reason_codes + reason_codes + ["CONTINUITY_ACCEPTED"]))

    groups.append({"segments": current_segments, "reason_codes": list(dict.fromkeys(current_reason_codes + ["CONTINUITY_CLUSTER"]))})
    return groups


def _segment_continuity_score(previous: SectionSegment, current: SectionSegment, *, page_lookup: dict[int, Any]) -> tuple[float, list[str]]:
    previous_page = page_lookup.get(previous.page_index)
    current_page = page_lookup.get(current.page_index)
    previous_height = float(previous_page.height or 1.0) if previous_page is not None else 1.0
    current_height = float(current_page.height or 1.0) if current_page is not None else 1.0
    previous_width = float(previous_page.width or 1.0) if previous_page is not None else 1.0
    current_width = float(current_page.width or 1.0) if current_page is not None else 1.0

    if previous.page_index == current.page_index:
        vertical_gap = _section_vertical_gap(previous, current, page_lookup=page_lookup)
        gap_limit = _adaptive_gap_limit(previous, current, page_lookup=page_lookup)
        spacing_score = max(0.0, 1.0 - min(vertical_gap / gap_limit, 1.0))
        topology_score = 1.0 if current.start_order == previous.end_order + 1 else 0.7
    else:
        page_delta = max(1, current.page_index - previous.page_index)
        page_transition_score = 0.58 if page_delta == 1 else 0.42
        previous_bottom = previous.bbox.y1 / max(previous_height, 1.0)
        current_top = current.bbox.y0 / max(current_height, 1.0)
        if previous_bottom > 0.72 and current_top < 0.32:
            page_transition_score += 0.16
        spacing_score = min(page_transition_score, 1.0)
        topology_score = 0.72 if page_delta == 1 else 0.5

    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_limit = max(min(previous_width, current_width) * 0.12, 18.0)
    alignment_score = max(0.0, 1.0 - min(x_shift / alignment_limit, 1.0))

    width_delta = abs(current.bbox.width - previous.bbox.width)
    width_limit = max(min(previous_width, current_width) * 0.18, 24.0)
    width_score = max(0.0, 1.0 - min(width_delta / width_limit, 1.0))

    confidence_total = 0.0
    if previous.confidence is not None:
        confidence_total += previous.confidence
    if current.confidence is not None:
        confidence_total += current.confidence
    confidence_score = min(confidence_total / 2.0, 1.0) if confidence_total else 0.55

    score = (0.36 * spacing_score) + (0.3 * alignment_score) + (0.18 * width_score) + (0.16 * topology_score)
    score = (score * 0.8) + (confidence_score * 0.2)
    reasons = [
        f"spacing={round(spacing_score, 3)}",
        f"alignment={round(alignment_score, 3)}",
        f"width={round(width_score, 3)}",
        f"topology={round(topology_score, 3)}",
        f"confidence={round(confidence_score, 3)}",
    ]
    return max(0.0, min(score, 1.0)), reasons


def _section_vertical_gap(previous: SectionSegment, current: SectionSegment, *, page_lookup: dict[int, Any]) -> float:
    if previous.page_index != current.page_index:
        return 0.0
    return max(0.0, current.bbox.y0 - previous.bbox.y1)


def _adaptive_gap_limit(previous: SectionSegment, current: SectionSegment, *, page_lookup: dict[int, Any]) -> float:
    previous_page = page_lookup.get(previous.page_index)
    current_page = page_lookup.get(current.page_index)
    previous_height = float(previous_page.height or 1.0) if previous_page is not None else 1.0
    current_height = float(current_page.height or 1.0) if current_page is not None else 1.0
    base_height = min(previous_height, current_height)
    return max(base_height * 0.09, 42.0)


def _is_heading_boundary(segment: SectionSegment, heading_by_region_id: dict[str, CandidateHeading]) -> bool:
    if segment.region_id is None:
        return False
    heading = heading_by_region_id.get(segment.region_id)
    # Treat lexical matches as authoritative boundaries even with lower visual score.
    if heading is None:
        return False
    if "LEXICAL_MATCH" in (heading.reason_codes or []):
        return True
    return heading.score >= 0.75


def _group_heading(section_segments: list[SectionSegment], heading_by_region_id: dict[str, CandidateHeading]) -> CandidateHeading | None:
    if not section_segments:
        return None
    first_region_id = section_segments[0].region_id
    if first_region_id is None:
        return None
    heading = heading_by_region_id.get(first_region_id)
    if heading is None:
        return None
    # Prefer lexical anchors even if score is below visual threshold
    if "LEXICAL_MATCH" in (heading.reason_codes or []):
        return heading
    if heading.score < 0.75:
        return None
    return heading


def _group_confidence(section_segments: list[SectionSegment], *, page_lookup: dict[int, Any]) -> float:
    if not section_segments:
        return 0.1
    if len(section_segments) == 1:
        single = section_segments[0]
        base = single.confidence if single.confidence is not None else 0.5
        return round(max(0.35, min(base + 0.1, 0.95)), 4)

    pair_scores = [
        _segment_continuity_score(previous, current, page_lookup=page_lookup)[0]
        for previous, current in zip(section_segments, section_segments[1:])
    ]
    continuity = float(median(pair_scores)) if pair_scores else 0.55
    region_count = sum(1 for segment in section_segments if segment.region_id is not None)
    unknown_count = sum(1 for segment in section_segments if segment.unknown_region_id is not None)
    coverage_bonus = min(region_count * 0.04, 0.16)
    penalty = min(unknown_count * 0.03, 0.09)
    return round(min(max((continuity * 0.82) + coverage_bonus - penalty, 0.0), 1.0), 4)


def _aggregate_section_ids(
    direct_region_ids: list[str],
    direct_unknown_region_ids: list[str],
    child_sections: list[Section],
) -> tuple[list[str], list[str]]:
    region_ids = list(direct_region_ids)
    unknown_region_ids = list(direct_unknown_region_ids)
    for child in child_sections:
        region_ids.extend(child.region_ids or child.direct_region_ids)
        unknown_region_ids.extend(child.unknown_region_ids or child.direct_unknown_region_ids)
    return list(dict.fromkeys(region_ids)), list(dict.fromkeys(unknown_region_ids))


def _link_child_sections(section: Section) -> None:
    for child in section.subsections:
        child.parent_section_id = section.section_id
        if child.subsections:
            _link_child_sections(child)