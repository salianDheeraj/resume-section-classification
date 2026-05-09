from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.core.versioning import PARSER_VERSION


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


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    line_id: str = Field(default_factory=lambda: f"line_{uuid4().hex}")
    line_index: int = 0
    text: str = ""
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    spans: list[Span] = Field(default_factory=list)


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


class CandidateHeading(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    heading_id: str = Field(default_factory=lambda: f"heading_{uuid4().hex}")
    text: str
    normalized_text: str = ""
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
    start_page: int
    end_page: int
    order_index: int = 0
    confidence: float = 0.0
    reason_codes: list[str] = Field(default_factory=list)
    heading_candidate_id: str | None = None
    region_ids: list[str] = Field(default_factory=list)
    unknown_region_ids: list[str] = Field(default_factory=list)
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
