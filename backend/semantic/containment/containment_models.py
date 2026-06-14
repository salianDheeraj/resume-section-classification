from __future__ import annotations

import uuid
from typing import Literal, List
from pydantic import BaseModel, Field, ConfigDict

class Valley(BaseModel):
    """
    Represents a localized gutter or whitespace valley in text projection density histograms.
    Used to penalize continuation paths that cross vertical columns or horizontal gutters.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    axis: Literal["x", "y"]
    start: float
    end: float
    width: float
    density_score: float  # Mean density in the valley
    severity: float       # Calculated penalty multiplier (0.0 to 1.0)

class ProjectionProfileResult(BaseModel):
    """
    Histogram analysis of whitespace valleys and low-density gutters along X and Y axes on a page.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    page_index: int
    x_valleys: List[Valley] = Field(default_factory=list)
    y_valleys: List[Valley] = Field(default_factory=list)

class AlignmentCluster(BaseModel):
    """
    Represents a persistent alignment band (fuzzy margin alignment group) for a page.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    cluster_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    mean_x0: float
    variance: float
    span_ids: List[uuid.UUID] = Field(default_factory=list)
    confidence: float

class AlignmentClusterResult(BaseModel):
    """
    Grouping of alignment bands detected on a page.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    page_index: int
    clusters: List[AlignmentCluster] = Field(default_factory=list)


class LocalizedBand(BaseModel):
    """
    Ephemeral Y-bounded refinement band for localized X-projection analysis.
    Runtime-only construct used to detect local column structure.
    NOT stored in ISR. NOT persistent topology.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    band_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    y0: float  # Top boundary
    y1: float  # Bottom boundary
    source_valley_id: str  # Which Y-valley generated this band
    confidence: float = Field(default=0.5)


class LocalizedValley(BaseModel):
    """
    Ephemeral localized whitespace valley detected within a Y-bounded band.
    Runtime-only spatial hint for continuation containment.
    NOT stored in ISR. NOT semantic truth.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    valley_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    x0: float  # Left edge (in document coordinates)
    x1: float  # Right edge (in document coordinates)
    y0: float  # Top edge of parent band
    y1: float  # Bottom edge of parent band
    axis: Literal["x"] = "x"  # Always X-axis for localized valleys
    confidence: float  # 0.0 to 1.0 localized severity
    source_band_id: str  # Parent band identifier
    runtime_metadata: dict = Field(default_factory=dict)  # Ephemeral debugging data
