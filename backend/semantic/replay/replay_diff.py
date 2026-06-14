"""
Replay diff model.
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReplayDiff(BaseModel):
    model_config = ConfigDict(frozen=True)

    from_cursor: int = Field(...)
    to_cursor: int = Field(...)
    added_entry_ids: list[UUID] = Field(default_factory=list)
    removed_entry_ids: list[UUID] = Field(default_factory=list)
    added_mutation_ids: list[UUID] = Field(default_factory=list)
    changed_overlay_ids: list[UUID] = Field(default_factory=list)
    changed_confidence_edge_ids: list[UUID] = Field(default_factory=list)
