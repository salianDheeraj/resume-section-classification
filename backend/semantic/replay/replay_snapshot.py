"""
Immutable replay snapshot.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReplaySnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    snapshot_id: UUID = Field(...)
    replay_cursor: int = Field(...)
    workspace_projection_id: UUID = Field(...)
    visible_mutation_ids: list[UUID] = Field(default_factory=list)
    ambiguity_overlay_ids: list[UUID] = Field(default_factory=list)
    confidence_graph_id: UUID = Field(...)
    created_at: datetime = Field(default_factory=datetime.now)
