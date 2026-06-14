"""
Ambiguity overlay models.

Ambiguity overlays are explicit, replay-safe uncertainty surfaces.
They do not resolve structure; they only expose localized ambiguity.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AmbiguityOverlay(BaseModel):
    """Immutable ambiguity overlay."""

    model_config = ConfigDict(frozen=True)

    overlay_id: UUID = Field(..., description="Unique overlay ID")
    workspace_id: UUID = Field(..., description="Workspace this overlay belongs to")
    ambiguity_type: str = Field(..., description="Explicit ambiguity source/type")
    affected_entry_ids: list[UUID] = Field(default_factory=list)
    affected_section_ids: list[UUID] = Field(default_factory=list)
    confidence_spread: float = Field(..., description="Confidence spread in [0,1]")
    candidate_labels: list[str] = Field(default_factory=list)
    supporting_edge_ids: list[UUID] = Field(default_factory=list)
    overlay_severity: str = Field(..., description="Severity label")
    created_at: datetime = Field(default_factory=datetime.now)
