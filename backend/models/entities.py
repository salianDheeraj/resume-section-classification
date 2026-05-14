from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.core.versioning import PARSER_VERSION


class SectionType(str, Enum):
    """Resume section classification types."""
    PERSONAL_DETAILS = "personal_details"
    CAREER_OBJECTIVE = "career_objective"
    EDUCATION_QUALIFICATION = "education_qualification"
    TECHNICAL_SKILLS = "technical_skills"
    PROJECT = "project"
    INTERNSHIP = "internship"
    CO_CURRICULAR = "co_curricular"
    IMAGE = "image"
    ACHIEVEMENT = "achievement"
    EXPERIENCE = "experience"  # Fallback for work experience not in above categories
    UNKNOWN = "unknown"  # Default fallback


class BoundingBox(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0


class Span(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    span_id: str = Field(default_factory=lambda: f"span_{uuid4().hex}")
    text: str
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    sequence_index: int = 0
    font_name: str | None = None
    font_size: float | None = None
    flags: int | None = None
    color: str | None = None
    
    # Lineage tracking
    pymupdf_span_index: int | None = None  # Original index in PyMuPDF block
    created_by_stage: str = "span_extraction"  # Always "span_extraction" for leaves


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    line_id: str = Field(default_factory=lambda: f"line_{uuid4().hex}")
    line_index: int = 0
    text: str = ""
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    spans: list[Span] = Field(default_factory=list)
    
    # Lineage tracking
    source_span_ids: list[str] = Field(default_factory=list)  # Which spans were assembled into this line
    pymupdf_line_index: int | None = None  # Original line index in PyMuPDF block
    created_by_stage: str = "line_assembly"  # "span_assembly" or "line_assembly"
    merge_reason: str | None = None  # Why spans were stitched (e.g., "sequential on y-range")
    source_bbox_ranges: list[list[float]] = Field(default_factory=list)  # Original bboxes before assembly


class Block(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    block_id: str = Field(default_factory=lambda: f"block_{uuid4().hex}")
    block_index: int = 0
    text: str = ""
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    block_type: str | None = None
    lines: list[Line] = Field(default_factory=list)
    
    # Lineage tracking
    source_line_ids: list[str] = Field(default_factory=list)  # Lines that form this block
    source_span_ids: list[str] = Field(default_factory=list)  # Flattened for full traceability
    pymupdf_block_index: int | None = None  # Original block index from PyMuPDF
    pymupdf_block_size_bytes: int | None = None  # Original JSON size
    created_by_stage: str = "block_construction"  # "block_construction", "block_merge", or "normalization"
    parent_block_ids: list[str] = Field(default_factory=list)  # If split from another block
    merge_operations: list[dict[str, Any]] = Field(default_factory=list)  # History of merges that created this
    merge_history: list[str] = Field(default_factory=list)  # Human-readable merge description


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    page_id: str = Field(default_factory=lambda: f"page_{uuid4().hex}")
    page_index: int
    width: float | None = None
    height: float | None = None
    rotation: int = 0
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    blocks: list[Block] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Region(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    region_id: str = Field(default_factory=lambda: f"region_{uuid4().hex}")
    page_index: int
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    block_ids: list[str] = Field(default_factory=list)
    label: str | None = None
    confidence: float | None = None
    trace_ids: list[str] = Field(default_factory=list)


class ReadingOrderNode(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    node_id: str = Field(default_factory=lambda: f"ron_{uuid4().hex}")
    block_id: str
    page_index: int
    order_index: int
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    region_id: str | None = None
    child_node_ids: list[str] = Field(default_factory=list)
    trace_ids: list[str] = Field(default_factory=list)
    # Ownership fields (phase 6) -- ownership is primary semantic truth
    owner: str | None = None
    ownership_confidence: float | None = None
    ownership_reason: list[str] = Field(default_factory=list)


class CandidateHeading(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    heading_id: str = Field(default_factory=lambda: f"heading_{uuid4().hex}")
    text: str
    normalized_text: str = ""
    section_type: SectionType = SectionType.UNKNOWN
    page_index: int
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    score: float = 0.0
    reason_codes: list[str] = Field(default_factory=list)
    source_node_id: str | None = None
    region_id: str | None = None
    trace_ids: list[str] = Field(default_factory=list)


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    section_id: str = Field(default_factory=lambda: f"section_{uuid4().hex}")
    title: str
    section_type: SectionType = SectionType.UNKNOWN
    start_page: int
    end_page: int
    order_index: int = 0
    confidence: float = 0.0
    reason_codes: list[str] = Field(default_factory=list)
    heading_candidate_id: str | None = None
    parent_section_id: str | None = None
    group_index: int | None = None
    start_region_index: int | None = None
    end_region_index: int | None = None
    direct_region_ids: list[str] = Field(default_factory=list)
    direct_unknown_region_ids: list[str] = Field(default_factory=list)
    region_ids: list[str] = Field(default_factory=list)
    unknown_region_ids: list[str] = Field(default_factory=list)
    subsections: list["Section"] = Field(default_factory=list)
    boundary_reason_codes: list[str] = Field(default_factory=list)
    ownership_reason_codes: list[str] = Field(default_factory=list)
    trace_ids: list[str] = Field(default_factory=list)


class UnknownRegion(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    unknown_region_id: str = Field(default_factory=lambda: f"unknown_{uuid4().hex}")
    page_index: int
    bbox: BoundingBox
    reason: str
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    block_ids: list[str] = Field(default_factory=list)
    trace_ids: list[str] = Field(default_factory=list)


class ParseTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    trace_id: str = Field(default_factory=lambda: f"trace_{uuid4().hex}")
    document_id: str
    stage: str
    event: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    input_artifacts: list[str] = Field(default_factory=list)
    output_artifacts: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    document_id: str = Field(default_factory=lambda: f"doc_{uuid4().hex}")
    source_path: Path
    parser_version: str = PARSER_VERSION
    fingerprint: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)
    pages: list[Page] = Field(default_factory=list)
    regions: list[Region] = Field(default_factory=list)
    reading_order_nodes: list[ReadingOrderNode] = Field(default_factory=list)
    candidate_headings: list[CandidateHeading] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    unknown_regions: list[UnknownRegion] = Field(default_factory=list)
    traces: list[ParseTrace] = Field(default_factory=list)

    @property
    def page_count(self) -> int:
        return len(self.pages)


Section.model_rebuild()
