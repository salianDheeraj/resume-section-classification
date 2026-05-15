from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4

from backend.models import BoundingBox, Line


class BoundaryEventType(str, Enum):
    BOUNDARY_Y_GAP = "BOUNDARY_Y_GAP"
    BOUNDARY_FONT_SHIFT = "BOUNDARY_FONT_SHIFT"
    BOUNDARY_UPPERCASE_HEADING = "BOUNDARY_UPPERCASE_HEADING"
    BOUNDARY_X_RESET = "BOUNDARY_X_RESET"
    BOUNDARY_INDENT_CHANGE = "BOUNDARY_INDENT_CHANGE"
    BOUNDARY_ALIGNMENT_SHIFT = "BOUNDARY_ALIGNMENT_SHIFT"
    BOUNDARY_BULLET_SEQUENCE = "BOUNDARY_BULLET_SEQUENCE"
    BOUNDARY_COLUMN_BREAK = "BOUNDARY_COLUMN_BREAK"


class BoundaryFamily(str, Enum):
    VERTICAL = "vertical"
    TYPOGRAPHY = "typography"
    HORIZONTAL = "horizontal"
    HEADING = "heading"
    STRUCTURE = "structure"


@dataclass(slots=True, frozen=True)
class BoundaryEvent:
    event_type: BoundaryEventType
    confidence: float
    metadata: dict[str, Any]
    source_line_ids: list[str]
    family: BoundaryFamily


@dataclass(slots=True, frozen=True)
class SplitDecision:
    split_after_line: int
    source_block_id: str
    source_pymupdf_block_id: str
    events: list[BoundaryEvent]
    split_reason: str

@dataclass(slots=True, frozen=True)
class SuppressedSplitOpportunity:
    split_after_line: int
    source_block_id: str
    source_pymupdf_block_id: str
    events: list[BoundaryEvent]
    suppression_reason: str


@dataclass(slots=True)
class Fragment:
    fragment_id: str = field(default_factory=lambda: f"fragment_{uuid4().hex}")
    page_index: int = 0
    source_pymupdf_block_id: str = ""
    source_line_ids: list[str] = field(default_factory=list)
    source_span_ids: list[str] = field(default_factory=list)
    text: str = ""
    bbox: BoundingBox | None = None
    fragmentation_events: list[BoundaryEvent] = field(default_factory=list)
    boundary_confidence: float = 0.0
    fragmentation_reason: str = ""
    parent_fragment_id: str | None = None
    created_by_stage: str = "fragmentation"


@dataclass(slots=True)
class GeometryContinuityMetrics:
    line_count: int
    y_gap_median: float
    y_gap_max: float
    x_reset_count: int
    font_shift_count: int


@dataclass(slots=True)
class TransportBlockFragmentationTrace:
    source_block_id: str
    source_pymupdf_block_id: str
    page_index: int
    source_line_ids: list[str]
    source_span_ids: list[str]
    source_bbox: BoundingBox
    fragments: list[Fragment]
    split_decisions: list[SplitDecision]
    boundary_events: list[BoundaryEvent]
    geometry_metrics: GeometryContinuityMetrics


@dataclass(slots=True)
class FragmentationStageReport:
    document_id: str
    page_count: int
    source_block_count: int
    fragment_count: int
    split_count: int
    average_lines_per_fragment: float
    oversized_fragment_count: int
    orphan_fragment_count: int
    suppressed_split_count: int
    traces: list[TransportBlockFragmentationTrace]


def model_to_jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "__dataclass_fields__"):
        data = asdict(value)
        return {key: model_to_jsonable(item) for key, item in data.items()}
    if isinstance(value, dict):
        return {key: model_to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [model_to_jsonable(item) for item in value]
    return value


def line_height(line: Line) -> float:
    return max(line.bbox.y1 - line.bbox.y0, 1.0)


def line_text(line: Line) -> str:
    if line.text:
        return line.text
    return "".join(span.text for span in line.spans)
