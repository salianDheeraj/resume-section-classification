from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median

from backend.core.extraction.geometry import bbox_union
from backend.core.pipeline import PipelineContext
from backend.models import Block, Document, Line, ParseTrace
from backend.storage.artifacts import ArtifactStore

from .artifacts import save_stage2_fragmentation_artifact
from .boundary_detection import build_block_profile, detect_boundary_events
from .models import (
    BoundaryEvent,
    Fragment,
    FragmentationStageReport,
    GeometryContinuityMetrics,
    SplitDecision,
    SuppressedSplitOpportunity,
    TransportBlockFragmentationTrace,
)
from backend.core.validation import ValidationMode, FailureTaxonomy, assert_invariant


@dataclass(slots=True)
class FragmentationStage:
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext | None = None) -> Document:
        if context is None:
            from pathlib import Path as _Path
            context = PipelineContext(run_id="test", parser_version="test", storage_root=_Path("."))
        fragmented_document, report = fragment_document(document, context)

        if self.store is not None:
            artifact_path = save_stage2_fragmentation_artifact(self.store, document=fragmented_document, report=report)
            fragmented_document.traces.append(
                ParseTrace(
                    document_id=fragmented_document.document_id,
                    stage="fragmentation",
                    event="stage2_fragmentation_artifact_saved",
                    created_at=datetime.now(timezone.utc),
                    output_artifacts=[str(artifact_path)],
                    details={
                        "fragment_count": report.fragment_count,
                        "split_count": report.split_count,
                    },
                )
            )

        return fragmented_document


def fragment_document(document: Document, context: PipelineContext) -> tuple[Document, FragmentationStageReport]:
    result = document.model_copy(deep=True)
    traces: list[TransportBlockFragmentationTrace] = []
    source_block_count = 0
    fragment_count = 0
    split_count = 0
    suppressed_split_count = 0
    oversized_fragment_count = 0
    orphan_fragment_count = 0
    total_line_count = 0

    for page in result.pages:
        source_blocks = list(page.blocks)
        source_block_count += len(source_blocks)

        fragmented_blocks: list[Block] = []
        page_split_debug: list[dict[str, object]] = []
        page_suppressed_debug: list[dict[str, object]] = []
        page_fragment_debug: list[dict[str, object]] = []

        for source_block in source_blocks:
            block_fragments, block_trace, suppressed_opportunities = _fragment_transport_block(page_index=page.page_index, source_block=source_block, page_width=page.width or 1.0)
            traces.append(block_trace)
            fragment_count += len(block_fragments)
            split_count += len(block_trace.split_decisions)
            suppressed_split_count += len(suppressed_opportunities)
            page_split_debug.extend(_split_decision_debug_rows(block_trace))
            page_suppressed_debug.extend(_suppressed_split_debug_rows(suppressed_opportunities))
            fragmented_blocks.extend(_fragment_to_blocks(source_block=source_block, fragments=block_fragments))

        fragmented_blocks.sort(key=lambda block: (block.bbox.y0, block.bbox.x0, block.block_index))
        for block_index, block in enumerate(fragmented_blocks):
            block.block_index = block_index
            total_line_count += len(block.lines)
            if _is_oversized_fragment(block):
                oversized_fragment_count += 1
            if not block.source_line_ids or not block.source_span_ids:
                orphan_fragment_count += 1
                assert_invariant(
                    False,
                    context.validation_mode,
                    FailureTaxonomy.SPAN_PROVENANCE_LOSS,
                    "fragmentation",
                    "Fragment lost source lineage (orphan fragment).",
                    affected_ids=[block.block_id],
                    violations_record=context.violations,
                )
            
            assert_invariant(
                block.bbox.height > 0 and block.bbox.width > 0,
                context.validation_mode,
                FailureTaxonomy.FRAGMENT_GEOMETRY_INVALID,
                "fragmentation",
                "Fragment geometry is empty or invalid.",
                affected_ids=[block.block_id],
                violations_record=context.violations,
            )

            page_fragment_debug.append(_fragment_debug_row(block))

        page.blocks = fragmented_blocks
        page.metadata = dict(page.metadata)
        page.metadata["fragmentation"] = {
            "source_block_count": len(source_blocks),
            "fragment_count": len(fragmented_blocks),
            "split_count": len(page_split_debug),
            "suppressed_split_count": len(page_suppressed_debug),
            "oversized_fragment_count": sum(1 for block in fragmented_blocks if _is_oversized_fragment(block)),
            "orphan_fragment_count": sum(1 for block in fragmented_blocks if not block.source_line_ids or not block.source_span_ids),
            "average_lines_per_fragment": round((sum(len(block.lines) for block in fragmented_blocks) / max(len(fragmented_blocks), 1)), 4),
            "splits": page_split_debug,
            "suppressed_splits": page_suppressed_debug,
            "fragments": page_fragment_debug,
        }

    report = FragmentationStageReport(
        document_id=result.document_id,
        page_count=result.page_count,
        source_block_count=source_block_count,
        fragment_count=fragment_count,
        split_count=split_count,
        average_lines_per_fragment=round(total_line_count / max(fragment_count, 1), 4),
        oversized_fragment_count=oversized_fragment_count,
        orphan_fragment_count=orphan_fragment_count,
        suppressed_split_count=suppressed_split_count,
        traces=traces,
    )

    result.metadata = dict(result.metadata)
    result.metadata["fragmentation"] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_block_count": source_block_count,
        "fragment_count": fragment_count,
        "split_count": split_count,
        "suppressed_split_count": suppressed_split_count,
        "average_lines_per_fragment": report.average_lines_per_fragment,
        "oversized_fragment_count": oversized_fragment_count,
        "orphan_fragment_count": orphan_fragment_count,
        "stage": "fragmentation",
    }
    result.traces.append(
        ParseTrace(
            document_id=result.document_id,
            stage="fragmentation",
            event="transport_blocks_fragmented",
            created_at=datetime.now(timezone.utc),
            details={
                "source_block_count": source_block_count,
                "fragment_count": fragment_count,
                "split_count": split_count,
                "suppressed_split_count": suppressed_split_count,
            },
        )
    )
    return result, report


def _fragment_transport_block(*, page_index: int, source_block: Block, page_width: float) -> tuple[list[Fragment], TransportBlockFragmentationTrace, list[SuppressedSplitOpportunity]]:
    lines = list(source_block.lines)
    if not lines:
        fragment = _build_fragment(
            page_index=page_index,
            source_block=source_block,
            lines=[],
            events=[],
            split_reason="NO_LINES_IN_SOURCE_BLOCK",
        )
        metrics = GeometryContinuityMetrics(line_count=0, y_gap_median=0.0, y_gap_max=0.0, x_reset_count=0, font_shift_count=0)
        trace = TransportBlockFragmentationTrace(
            source_block_id=source_block.block_id,
            source_pymupdf_block_id=_source_pymupdf_block_id(page_index, source_block),
            page_index=page_index,
            source_line_ids=[],
            source_span_ids=[],
            source_bbox=source_block.bbox,
            fragments=[fragment],
            split_decisions=[],
            boundary_events=[],
            geometry_metrics=metrics,
        )
        return [fragment], trace, []

    profile = build_block_profile(lines, page_width=page_width)
    current_lines: list[Line] = [lines[0]]
    fragments: list[Fragment] = []
    split_decisions: list[SplitDecision] = []
    suppressed_opportunities: list[SuppressedSplitOpportunity] = []
    split_boundary_events: list[BoundaryEvent] = []
    all_boundary_events: list[BoundaryEvent] = []

    for prev_line, current_line in zip(lines, lines[1:]):
        result = detect_boundary_events(prev_line, current_line, profile=profile)
        all_boundary_events.extend(result.events)

        if result.should_split:
            split_decisions.append(
                SplitDecision(
                    split_after_line=prev_line.line_index,
                    source_block_id=source_block.block_id,
                    source_pymupdf_block_id=_source_pymupdf_block_id(page_index, source_block),
                    events=result.events,
                    split_reason=result.split_reason,
                )
            )
            fragments.append(
                _build_fragment(
                    page_index=page_index,
                    source_block=source_block,
                    lines=current_lines,
                    events=split_boundary_events,
                    split_reason=result.split_reason,
                )
            )
            split_boundary_events = list(result.events)
            current_lines = [current_line]
            continue

        if result.suppressed_reasons:
            suppressed_opportunities.append(
                SuppressedSplitOpportunity(
                    split_after_line=prev_line.line_index,
                    source_block_id=source_block.block_id,
                    source_pymupdf_block_id=_source_pymupdf_block_id(page_index, source_block),
                    events=result.events,
                    suppression_reason=";".join(result.suppressed_reasons),
                )
            )

        current_lines.append(current_line)

    fragments.append(
        _build_fragment(
            page_index=page_index,
            source_block=source_block,
            lines=current_lines,
            events=split_boundary_events,
            split_reason="TERMINAL_FRAGMENT",
        )
    )

    y_gaps = [line_b.bbox.y0 - line_a.bbox.y1 for line_a, line_b in zip(lines, lines[1:]) if (line_b.bbox.y0 - line_a.bbox.y1) > 0]
    x_resets = [event for event in all_boundary_events if event.event_type.value == "BOUNDARY_X_RESET"]
    font_shifts = [event for event in all_boundary_events if event.event_type.value == "BOUNDARY_FONT_SHIFT"]
    metrics = GeometryContinuityMetrics(
        line_count=len(lines),
        y_gap_median=median(y_gaps) if y_gaps else 0.0,
        y_gap_max=max(y_gaps) if y_gaps else 0.0,
        x_reset_count=len(x_resets),
        font_shift_count=len(font_shifts),
    )

    trace = TransportBlockFragmentationTrace(
        source_block_id=source_block.block_id,
        source_pymupdf_block_id=_source_pymupdf_block_id(page_index, source_block),
        page_index=page_index,
        source_line_ids=[line.line_id for line in lines],
        source_span_ids=[span.span_id for line in lines for span in line.spans],
        source_bbox=source_block.bbox,
        fragments=fragments,
        split_decisions=split_decisions,
        boundary_events=all_boundary_events,
        geometry_metrics=metrics,
    )
    return fragments, trace, suppressed_opportunities


def _build_fragment(*, page_index: int, source_block: Block, lines: list[Line], events: list[BoundaryEvent], split_reason: str) -> Fragment:
    line_ids = [line.line_id for line in lines]
    span_ids = [span.span_id for line in lines for span in line.spans]
    fragment_text = "\n".join((line.text or "").strip() for line in lines if (line.text or "").strip())
    fragment_bbox = bbox_union([line.bbox for line in lines]) if lines else source_block.bbox

    if events:
        boundary_confidence = max(event.confidence for event in events)
    else:
        boundary_confidence = 0.0

    return Fragment(
        page_index=page_index,
        source_pymupdf_block_id=_source_pymupdf_block_id(page_index, source_block),
        source_line_ids=line_ids,
        source_span_ids=span_ids,
        text=fragment_text or source_block.text,
        bbox=fragment_bbox,
        fragmentation_events=list(events),
        boundary_confidence=boundary_confidence,
        fragmentation_reason=split_reason,
        created_by_stage="fragmentation",
    )


def _fragment_to_blocks(*, source_block: Block, fragments: list[Fragment]) -> list[Block]:
    source_line_lookup = {line.line_id: line for line in source_block.lines}
    blocks: list[Block] = []

    for fragment in fragments:
        fragment_lines = [source_line_lookup[line_id] for line_id in fragment.source_line_ids if line_id in source_line_lookup]
        block_bbox = fragment.bbox or source_block.bbox
        block_text = fragment.text or source_block.text

        event_types = [event.event_type.value for event in fragment.fragmentation_events]
        block = Block(
            block_index=source_block.block_index,
            text=block_text,
            bbox=block_bbox,
            raw_bbox=block_bbox.model_copy(deep=True),
            normalized_bbox=None,
            block_type=source_block.block_type,
            lines=fragment_lines,
            source_line_ids=list(fragment.source_line_ids),
            source_span_ids=list(fragment.source_span_ids),
            parent_block_ids=[source_block.block_id],
            created_by_stage="fragmentation",
            pymupdf_block_index=source_block.pymupdf_block_index,
            pymupdf_block_size_bytes=source_block.pymupdf_block_size_bytes,
            merge_operations=[
                {
                    "operation_type": "fragmentation_split",
                    "source_fragment_id": fragment.fragment_id,
                    "source_pymupdf_block_id": fragment.source_pymupdf_block_id,
                    "boundary_events": event_types,
                    "fragmentation_reason": fragment.fragmentation_reason,
                }
            ],
            merge_history=[
                (
                    f"fragment:{fragment.fragment_id} reason:{fragment.fragmentation_reason} "
                    f"events:{','.join(event_types)}"
                )
            ],
        )
        blocks.append(block)

    return blocks


def _source_pymupdf_block_id(page_index: int, block: Block) -> str:
    if block.pymupdf_block_index is None:
        return f"p{page_index}_bunknown"
    return f"p{page_index}_b{block.pymupdf_block_index}"


def _split_decision_debug_rows(trace: TransportBlockFragmentationTrace) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for decision in trace.split_decisions:
        rows.append(
            {
                "split_after_line": decision.split_after_line,
                "events": [event.event_type.value for event in decision.events],
                "source_block_id": decision.source_pymupdf_block_id,
                "split_reason": decision.split_reason,
            }
        )
    return rows


def _suppressed_split_debug_rows(opportunities: list[SuppressedSplitOpportunity]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for opportunity in opportunities:
        rows.append(
            {
                "split_after_line": opportunity.split_after_line,
                "events": [event.event_type.value for event in opportunity.events],
                "source_block_id": opportunity.source_pymupdf_block_id,
                "suppression_reason": opportunity.suppression_reason,
            }
        )
    return rows


def _is_oversized_fragment(block: Block) -> bool:
    line_count = len(block.lines)
    text_length = len(block.text or "")
    return line_count >= 8 or text_length >= 420 or block.bbox.height >= 260


def _fragment_debug_row(block: Block) -> dict[str, object]:
    return {
        "block_id": block.block_id,
        "source_pymupdf_block_id": block.parent_block_ids[0] if block.parent_block_ids else None,
        "line_count": len(block.lines),
        "span_count": len(block.source_span_ids),
        "text_length": len(block.text or ""),
        "oversized": _is_oversized_fragment(block),
        "orphan": not block.source_line_ids or not block.source_span_ids,
        "boundary_confidence": None,
    }
