"""
Lineage-driven extraction boundary validator.

Traces provenance from PyMuPDF spans through line assembly → block construction → normalization.

Answers: "Which transformation first violated semantic boundary preservation?"
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from backend.core.extraction.pdf import extract_pdf_document
from backend.core.extraction.tracer import LineageTracer

LOGGER = logging.getLogger(__name__)


@dataclass
class LineageForensics:
    """Forensic findings from lineage analysis."""

    document_id: str
    pdf_path: Path
    total_spans: int
    total_lines: int
    total_blocks: int
    
    # Violations by transformation stage
    span_assembly_violations: int = 0
    line_assembly_violations: int = 0
    block_construction_violations: int = 0
    
    # Details of problematic blocks
    problematic_blocks: list[dict[str, Any]] = None  # Blocks with boundary violations
    
    # Diagnosis
    corruption_origin: str = ""  # Which stage introduced corruption
    affected_block_ids: list[str] = None
    recommendation: str = ""
    pymupdf_giant_hybrid_blocks: int = 0
    
    def __post_init__(self) -> None:
        if self.problematic_blocks is None:
            self.problematic_blocks = []
        if self.affected_block_ids is None:
            self.affected_block_ids = []


class LineageValidator:
    """Performs forensic lineage analysis on extraction boundaries."""

    def __init__(self, pdf_path: Path):
        self.pdf_path = pdf_path
        self.tracer = LineageTracer(enabled=True)

    def diagnose(self) -> LineageForensics:
        """Perform complete lineage forensics."""

        # Extract with lineage tracking enabled
        LOGGER.info(f"Extracting with lineage tracking: {self.pdf_path.name}")
        result = extract_pdf_document(self.pdf_path, lineage_tracer=self.tracer)
        document = result.raw_document

        # Analyze transformation violations
        tracer_summary = self.tracer.summarize()

        # Build forensic report
        forensics = LineageForensics(
            document_id=document.document_id,
            pdf_path=self.pdf_path,
            total_spans=tracer_summary["total_spans_extracted"],
            total_lines=tracer_summary["total_lines_assembled"],
            total_blocks=tracer_summary["total_blocks_constructed"],
            span_assembly_violations=tracer_summary["boundary_violations_by_stage"].get("span_assembly", 0),
            line_assembly_violations=tracer_summary["boundary_violations_by_stage"].get("line_assembly", 0),
            block_construction_violations=tracer_summary["boundary_violations_by_stage"].get("block_construction", 0),
            problematic_blocks=[],
            affected_block_ids=[],
        )

        # Collect block lineage across all pages and flag giant raw PyMuPDF blocks.
        for page in document.pages:
            for block in page.blocks:
                if not block.source_span_ids:
                    continue
                lineage = self.tracer.get_block_lineage(block.block_id)
                if not lineage:
                    continue

                block_trace = lineage.get("block_trace", {})
                is_giant_pymupdf_block = self._is_giant_pymupdf_block(block_trace)
                if is_giant_pymupdf_block:
                    forensics.pymupdf_giant_hybrid_blocks += 1
                    forensics.problematic_blocks.append(lineage)
                    forensics.affected_block_ids.append(block.block_id)

        # Determine corruption origin
        self._diagnose_corruption_origin(forensics, tracer_summary)

        return forensics

    def _diagnose_corruption_origin(self, forensics: LineageForensics, summary: dict[str, Any]) -> None:
        """Determine which transformation stage introduced corruption."""

        # Strongest evidence first: giant semantic-mixed block already exists in PyMuPDF input
        # and extraction applies no merge operations that could have introduced it.
        if forensics.pymupdf_giant_hybrid_blocks > 0:
            forensics.corruption_origin = "PYMUPDF_BLOCK_OUTPUT"
            forensics.recommendation = (
                f"Detected {forensics.pymupdf_giant_hybrid_blocks} giant PyMuPDF-origin block(s) "
                "with no extraction merge operations. This indicates the giant hybrid appears at "
                "the PyMuPDF block boundary, before downstream transformations. "
                "Direction: fragment PyMuPDF blocks on structural discontinuities "
                "(y-gaps, x-resets, indentation, typography transitions)."
            )
            return

        total_violations = (
            forensics.span_assembly_violations
            + forensics.line_assembly_violations
            + forensics.block_construction_violations
        )

        if total_violations == 0:
            forensics.corruption_origin = "NO_CORRUPTION_DETECTED"
            forensics.recommendation = (
                "All transformations preserved semantic boundaries. "
                "Corruption likely originates in downstream semantic analysis stages "
                "(regions, headings, sections). Focus debugging there."
            )
            return

        # Identify primary violation source
        if forensics.span_assembly_violations > 0:
            forensics.corruption_origin = "SPAN_ASSEMBLY"
            forensics.recommendation = (
                f"SPAN ASSEMBLY VIOLATIONS ({forensics.span_assembly_violations}): "
                "PyMuPDF spans are being stitched together incorrectly. "
                "Review span continuity detection in _extract_line(). "
                "Check for over-aggressive span stitching across typography boundaries."
            )
        elif forensics.line_assembly_violations > 0:
            forensics.corruption_origin = "LINE_ASSEMBLY"
            forensics.recommendation = (
                f"LINE ASSEMBLY VIOLATIONS ({forensics.line_assembly_violations}): "
                "Lines within a block are not semantically related. "
                "Review block construction logic in _extract_block(). "
                "Add checks for y-gaps, font transitions, and indentation changes."
            )
        elif forensics.block_construction_violations > 0:
            forensics.corruption_origin = "BLOCK_CONSTRUCTION"
            forensics.recommendation = (
                f"BLOCK CONSTRUCTION VIOLATIONS ({forensics.block_construction_violations}): "
                "PyMuPDF emits blocks that violate semantic boundaries. "
                "Add fragmentation logic to split PyMuPDF blocks on detected boundaries "
                "(font transitions, large y-gaps, x-resets, indentation changes)."
            )

    @staticmethod
    def _is_giant_pymupdf_block(block_trace: dict[str, Any]) -> bool:
        source_line_count = int(block_trace.get("source_line_count", 0) or 0)
        source_span_count = int(block_trace.get("source_span_count", 0) or 0)
        bbox = block_trace.get("pymupdf_bbox", [0.0, 0.0, 0.0, 0.0])
        if not isinstance(bbox, list) or len(bbox) != 4:
            return False
        try:
            height = float(bbox[3]) - float(bbox[1])
        except (TypeError, ValueError):
            return False

        merge_operations = block_trace.get("merge_operations", []) or []
        lines_were_merged = bool(block_trace.get("lines_were_merged", False))

        return (
            source_line_count >= 20
            and source_span_count >= 40
            and height >= 180.0
            and not lines_were_merged
            and len(merge_operations) == 0
        )

    def save_forensics(self, output_path: Path) -> None:
        """Save forensic report to JSON."""

        output_path.parent.mkdir(parents=True, exist_ok=True)

        forensics = self.diagnose()

        report = {
            "forensics": asdict(forensics),
            "tracer_summary": self.tracer.summarize(),
            "detail_note": (
                "For detailed lineage of specific blocks, consult tracer output. "
                "Each block's source_line_ids and source_span_ids trace back through transformations."
            ),
        }

        with open(output_path, "w") as f:
            json.dump(report, f, indent=2, default=str)

        LOGGER.info(f"Forensic report saved to {output_path}")
        self._print_summary(forensics)

    def _print_summary(self, forensics: LineageForensics) -> None:
        """Print human-readable forensic summary."""

        print("\n" + "=" * 80)
        print("EXTRACTION LINEAGE FORENSICS")
        print("=" * 80)
        print(f"PDF: {self.pdf_path.name}")
        print(f"Total Spans: {forensics.total_spans}")
        print(f"Total Lines: {forensics.total_lines}")
        print(f"Total Blocks: {forensics.total_blocks}")
        print(f"\nCorruption Origin: {forensics.corruption_origin}")
        print(f"Affected Blocks: {len(forensics.affected_block_ids)}")
        print("-" * 80)
        print(forensics.recommendation)
        print("=" * 80)

