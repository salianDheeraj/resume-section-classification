"""
Extraction layer lineage tracing for forensic boundary preservation analysis.

Tracks provenance through each transformation:
  PyMuPDF spans → Line assembly → Block construction → Normalization

Records immutable lineage at each stage:
  - source_span_ids: which PyMuPDF spans form this entity
  - source_line_ids: which lines form this block
  - created_by_stage: which transformation created this entity
  - merge_operation: if merged, what was merged and why
  - merge_reason: justification for merge (or boundary violation)

Enables forensic tracing: if block contains unrelated regions,
trace back to which transformation first violated boundary preservation.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class MergeOperation:
    """Records a single merge that created a structure."""

    operation_type: str  # "span_stitch", "line_merge", "block_merge"
    from_entities: list[str]  # IDs of entities being merged
    boundary_signals: dict[str, Any] = field(default_factory=dict)  # Y-gaps, font transitions, etc.
    boundary_violation: bool = False  # Whether merge violated observed boundary
    reason: str = ""  # Why merge was performed


@dataclass(slots=True)
class SpanExtractionTrace:
    """Trace for individual PyMuPDF span extraction."""

    span_id: str
    pymupdf_span_index: int
    bbox: list[float]
    text: str
    font_name: str | None
    font_size: float | None
    flags: int | None


@dataclass(slots=True)
class LineAssemblyTrace:
    """Trace for line assembly (stitching spans together)."""

    line_id: str
    pymupdf_line_index: int | None
    source_span_ids: list[str]
    source_span_count: int
    bbox: list[float]
    text_preview: str
    
    # Merge details
    spans_were_stitched: bool = False  # Whether spans needed stitching
    stitch_operation: MergeOperation | None = None
    
    # Boundary signals observed during assembly
    font_transitions: list[dict[str, Any]] = field(default_factory=list)
    y_gaps_within_line: list[float] = field(default_factory=list)
    x_resets_within_line: list[float] = field(default_factory=list)


@dataclass(slots=True)
class BlockConstructionTrace:
    """Trace for primitive block construction (aggregating lines)."""

    block_id: str
    pymupdf_block_index: int
    pymupdf_block_type: int
    pymupdf_bbox: list[float]
    pymupdf_block_size_bytes: int
    
    source_line_ids: list[str]
    source_line_count: int
    source_span_ids: list[str]
    source_span_count: int
    
    text_preview: str
    
    # Merge details
    lines_were_merged: bool = False  # Whether lines needed merging
    merge_operations: list[MergeOperation] = field(default_factory=list)
    
    # Boundary signals observed during construction
    y_gaps_between_lines: list[float] = field(default_factory=list)  # Y-gaps ignored during construction
    font_transitions_between_lines: int = 0  # Font family changes across lines
    x_resets_observed: int = 0  # Column/section resets observed
    indentation_changes: list[float] = field(default_factory=list)  # Indent changes ignored
    
    # Boundary preservation assessment
    boundary_violations: list[str] = field(default_factory=list)  # Specific violations detected
    is_likely_hybrid: bool = False  # Structural integrity assessment
    

class LineageTracer:
    """Tracks provenance through extraction transformation stages."""

    def __init__(self, *, enabled: bool = True):
        self.enabled = enabled
        self.span_traces: dict[str, SpanExtractionTrace] = {}
        self.line_traces: dict[str, LineAssemblyTrace] = {}
        self.block_traces: dict[str, BlockConstructionTrace] = {}

    def record_span_extraction(
        self,
        span_id: str,
        pymupdf_span_index: int,
        bbox: list[float],
        text: str,
        font_name: str | None = None,
        font_size: float | None = None,
        flags: int | None = None,
    ) -> None:
        """Record extraction of individual PyMuPDF span."""
        
        if not self.enabled:
            return
        
        trace = SpanExtractionTrace(
            span_id=span_id,
            pymupdf_span_index=pymupdf_span_index,
            bbox=bbox,
            text=text,
            font_name=font_name,
            font_size=font_size,
            flags=flags,
        )
        self.span_traces[span_id] = trace

    def record_line_assembly(
        self,
        line_id: str,
        pymupdf_line_index: int | None,
        source_span_ids: list[str],
        bbox: list[float],
        text: str,
        spans_were_stitched: bool = False,
        stitch_boundary_signals: dict[str, Any] | None = None,
        stitch_reason: str = "",
    ) -> None:
        """Record assembly of spans into a line."""
        
        if not self.enabled:
            return
        
        stitch_op = None
        if spans_were_stitched:
            stitch_op = MergeOperation(
                operation_type="span_stitch",
                from_entities=source_span_ids,
                boundary_signals=stitch_boundary_signals or {},
                reason=stitch_reason,
            )
        
        trace = LineAssemblyTrace(
            line_id=line_id,
            pymupdf_line_index=pymupdf_line_index,
            source_span_ids=source_span_ids,
            source_span_count=len(source_span_ids),
            bbox=bbox,
            text_preview=text[:60].replace("\n", " "),
            spans_were_stitched=spans_were_stitched,
            stitch_operation=stitch_op,
        )
        self.line_traces[line_id] = trace

    def record_block_construction(
        self,
        block_id: str,
        pymupdf_block_index: int,
        pymupdf_block_type: int,
        pymupdf_bbox: list[float],
        pymupdf_block_size_bytes: int,
        source_line_ids: list[str],
        source_span_ids: list[str],
        bbox: list[float],
        text: str,
        lines_were_merged: bool = False,
        merge_operations: list[MergeOperation] | None = None,
        boundary_violations: list[str] | None = None,
    ) -> None:
        """Record construction of primitive block from lines."""
        
        if not self.enabled:
            return
        
        trace = BlockConstructionTrace(
            block_id=block_id,
            pymupdf_block_index=pymupdf_block_index,
            pymupdf_block_type=pymupdf_block_type,
            pymupdf_bbox=pymupdf_bbox,
            pymupdf_block_size_bytes=pymupdf_block_size_bytes,
            source_line_ids=source_line_ids,
            source_line_count=len(source_line_ids),
            source_span_ids=source_span_ids,
            source_span_count=len(source_span_ids),
            text_preview=text[:80].replace("\n", " "),
            lines_were_merged=lines_were_merged,
            merge_operations=merge_operations or [],
            boundary_violations=boundary_violations or [],
        )
        
        # Assess structural integrity
        if boundary_violations:
            trace.is_likely_hybrid = True
        
        self.block_traces[block_id] = trace

    def mark_boundary_violation(
        self,
        block_id: str,
        violation: str,
    ) -> None:
        """Record a specific boundary preservation violation."""
        
        if block_id in self.block_traces:
            self.block_traces[block_id].boundary_violations.append(violation)
            self.block_traces[block_id].is_likely_hybrid = True

    def get_block_lineage(self, block_id: str) -> dict[str, Any]:
        """Reconstruct complete lineage for a block."""
        
        if block_id not in self.block_traces:
            return {}
        
        block_trace = self.block_traces[block_id]
        
        # Trace back through lines
        line_details = []
        for line_id in block_trace.source_line_ids:
            if line_id in self.line_traces:
                line_trace = self.line_traces[line_id]
                
                # Trace back through spans
                span_details = []
                for span_id in line_trace.source_span_ids:
                    if span_id in self.span_traces:
                        span_details.append(asdict(self.span_traces[span_id]))
                
                line_details.append({
                    "line_id": line_id,
                    "line_trace": asdict(line_trace),
                    "source_spans": span_details,
                })
        
        return {
            "block_id": block_id,
            "block_trace": asdict(block_trace),
            "source_lines": line_details,
        }

    def summarize(self) -> dict[str, Any]:
        """Generate summary of transformation lineages."""
        
        violations_by_stage = {
            "span_assembly": 0,
            "line_assembly": 0,
            "block_construction": 0,
        }
        
        hybrid_blocks = 0
        for block_trace in self.block_traces.values():
            if block_trace.is_likely_hybrid:
                hybrid_blocks += 1
                for op in block_trace.merge_operations:
                    if op.boundary_violation:
                        if op.operation_type == "span_stitch":
                            violations_by_stage["span_assembly"] += 1
                        elif op.operation_type == "line_merge":
                            violations_by_stage["line_assembly"] += 1
                        elif op.operation_type == "block_merge":
                            violations_by_stage["block_construction"] += 1
        
        return {
            "total_spans_extracted": len(self.span_traces),
            "total_lines_assembled": len(self.line_traces),
            "total_blocks_constructed": len(self.block_traces),
            "hybrid_blocks_detected": hybrid_blocks,
            "boundary_violations_by_stage": violations_by_stage,
            "stages_with_violations": [
                stage for stage, count in violations_by_stage.items() if count > 0
            ],
        }

    def save_traces(self, output_path: Path) -> None:
        """Persist lineage traces to JSON."""
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        payload = {
            "summary": self.summarize(),
            "spans": [asdict(t) for t in self.span_traces.values()],
            "lines": [asdict(t) for t in self.line_traces.values()],
            "blocks": [asdict(t) for t in self.block_traces.values()],
        }
        
        with open(output_path, "w") as f:
            json.dump(payload, f, indent=2, default=str)
        
        LOGGER.info("lineage traces saved to %s", output_path)
