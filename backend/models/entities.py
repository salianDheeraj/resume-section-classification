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


class CoordinateSpace(str, Enum):
    """
    Identifies which coordinate system a BoundingBox lives in.
    This enum is STANDALONE — it is never embedded inside BoundingBox.
    BoundingBox remains pure geometry. Space identity is tracked separately
    via GeometryTransformRecord and GeometryElementProvenance.

    Transform chain order:
      PDF_SPACE -> NORMALIZED_SPACE -> VIEWPORT_SPACE -> CANVAS_SPACE -> DOM_SPACE
    """
    PDF_SPACE        = "PDF_SPACE"         # Raw PDF units (points), origin top-left, from PyMuPDF
    NORMALIZED_SPACE = "NORMALIZED_SPACE"  # Divided by page dims; both axes in [0.0, 1.0]
    VIEWPORT_SPACE   = "VIEWPORT_SPACE"    # Multiplied by rendered viewport pixel dims
    CANVAS_SPACE     = "CANVAS_SPACE"      # PDF.js canvas pixels after devicePixelRatio transform
    DOM_SPACE        = "DOM_SPACE"         # Final CSS pixels in the browser DOM overlay layer


class FlowRegime(str, Enum):
    """Deterministic structural flow regimes for macro topology."""
    LINEAR_FLOW_ZONE = "linear_flow_zone"
    COLUMNAR_FLOW_ZONE = "columnar_flow_zone"
    FLOATING_ISLAND_ZONE = "floating_island_zone"
    DENSE_METADATA_ZONE = "dense_metadata_zone"


class FlushReason(str, Enum):
    """Deterministic flush categories for local structural grouping."""
    ROOT_TRANSITION = "root_transition"
    ENTRY_START = "entry_start"
    LIST_TERMINATION = "list_termination"
    METADATA_BREAK = "metadata_break"
    GEOMETRY_DISCONTINUITY = "geometry_discontinuity"
    END_OF_SECTION = "end_of_section"


class StructuralConfidenceState(str, Enum):
    """Deterministic structural confidence representing parser certainty based on structural evidence."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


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
    # Topology Zone Ambiguity
    primary_zone_id: str | None = None
    secondary_zone_candidates: list[str] = Field(default_factory=list)
    zone_confidence: StructuralConfidenceState | None = None
    trace_ids: list[str] = Field(default_factory=list)


class TopologyEdge(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    source_zone_id: str
    target_zone_id: str
    traversal_reason: str
    traversal_priority: int


class LayoutZone(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    zone_id: str = Field(default_factory=lambda: f"zone_{uuid4().hex}")
    page_index: int
    bbox: BoundingBox
    regime: FlowRegime
    region_ids: list[str] = Field(default_factory=list)
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
    trace_ids: list[str] = Field(default_factory=list)


class LayoutTopology(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    zones: list[LayoutZone] = Field(default_factory=list)
    edges: list[TopologyEdge] = Field(default_factory=list)


class TraversalState(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    current_zone_id: str | None = None
    current_regime: FlowRegime | None = None
    traversal_history: list[str] = Field(default_factory=list)
    active_column_context: str | None = None


class TraversalDecisionTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    current_zone: str | None
    candidate_edges: list[str] = Field(default_factory=list)
    selected_edge: str | None
    selection_reason: str
    state_before: dict[str, Any]
    state_after: dict[str, Any]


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


class LocalGroup(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    local_group_id: str = Field(default_factory=lambda: f"localgroup_{uuid4().hex}")
    parent_section_id: str
    parent_local_group_id: str | None = None
    child_local_groups: list["LocalGroup"] = Field(default_factory=list)
    group_type: str = "entry_group"  # e.g., entry_group, metadata_group, list_group
    fragment_ids: list[str] = Field(default_factory=list)
    grouping_events: list[str] = Field(default_factory=list)
    flush_reason: FlushReason | None = None
    triggering_transition: str | None = None
    confidence: StructuralConfidenceState = StructuralConfidenceState.MEDIUM
    ambiguity_events: list[str] = Field(default_factory=list)
    page_index: int
    bbox: BoundingBox
    raw_bbox: BoundingBox | None = None
    normalized_bbox: BoundingBox | None = None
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
    local_groups: list[LocalGroup] = Field(default_factory=list)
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


class GeometryTransformRecord(BaseModel):
    """
    Records a single coordinate-space transformation.

    Captures the full transition: source space, target space, the actual
    scale factors and offsets applied, and the input/output bboxes.
    The transform is deterministically replayable from this record alone.

    transform_type values:
      "normalize"       — PDF_SPACE -> NORMALIZED_SPACE (divide by page dims)
      "denormalize"     — NORMALIZED_SPACE -> PDF_SPACE (multiply by page dims; for reversibility checks)
      "viewport_scale"  — NORMALIZED_SPACE -> VIEWPORT_SPACE (multiply by viewport dims)
      "canvas_scale"    — VIEWPORT_SPACE -> CANVAS_SPACE (multiply by devicePixelRatio)
      "bbox_union"      — aggregation within one space (e.g. merging block bboxes into region bbox)
    """
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    transform_id: str = Field(default_factory=lambda: f"xfm_{uuid4().hex}")
    source_space: CoordinateSpace
    target_space: CoordinateSpace
    transform_type: str
    input_bbox: BoundingBox
    output_bbox: BoundingBox
    scale_x: float
    scale_y: float
    offset_x: float = 0.0
    offset_y: float = 0.0
    page_width: float | None = None
    page_height: float | None = None
    stage: str = ""           # Pipeline stage that produced this transform
    is_reversible: bool = True  # False if lossy (e.g. integer rounding applied)


class GeometryElementProvenance(BaseModel):
    """
    Full coordinate-space transform chain for a single document element.
    Transforms are ordered from earliest to latest (PDF_SPACE first).
    """
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    element_id: str
    element_type: str   # "block" | "region" | "zone" | "overlay" | "reading_node"
    page_index: int
    transforms: list[GeometryTransformRecord] = Field(default_factory=list)
    invariant_violations: list[str] = Field(default_factory=list)


class PageDimensionRecord(BaseModel):
    """
    Records page dimension synchronization state between coordinate spaces.
    Used to detect aspect ratio distortion and scale drift.
    """
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    page_index: int
    pdf_width: float
    pdf_height: float
    viewport_width: float
    viewport_height: float
    scale_x: float           # viewport_width / pdf_width
    scale_y: float           # viewport_height / pdf_height
    sync_status: str         # "exact" | "scaled" | "mismatch"
    # Canvas/DOM hints — populated from frontend or derived from zoom
    device_pixel_ratio: float | None = None   # VIEWPORT -> CANVAS multiplier
    css_scale: float | None = None            # DOM CSS transform scale
    canvas_transform_hint: dict[str, Any] = Field(default_factory=dict)  # raw frontend hint payload


class GeometryAudit(BaseModel):
    """
    Document-level geometry audit artifact.
    Produced by GeometryAuditRunner (not a pipeline stage).
    Contains the full transform provenance for all elements, invariant
    violations, calibration anchors, and page dimension sync records.
    """
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    document_id: str
    audit_mode: str                                    # "strict" | "record_only"
    page_dimensions: list[PageDimensionRecord] = Field(default_factory=list)
    element_provenances: list[GeometryElementProvenance] = Field(default_factory=list)
    invariant_violations: list[str] = Field(default_factory=list)
    calibration_anchors: list[dict[str, Any]] = Field(default_factory=list)
    transform_summary: dict[str, Any] = Field(default_factory=dict)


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
    layout_topology: LayoutTopology | None = None
    reading_order_nodes: list[ReadingOrderNode] = Field(default_factory=list)
    candidate_headings: list[CandidateHeading] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    unknown_regions: list[UnknownRegion] = Field(default_factory=list)
    traces: list[ParseTrace] = Field(default_factory=list)
    traversal_traces: list[TraversalDecisionTrace] = Field(default_factory=list)
    geometry_audit: GeometryAudit | None = None

    @property
    def page_count(self) -> int:
        return len(self.pages)


Section.model_rebuild()
LocalGroup.model_rebuild()
