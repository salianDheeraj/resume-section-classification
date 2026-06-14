"""
Replay cursor model.
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReplayCursor(BaseModel):
    model_config = ConfigDict(frozen=True)

    cursor_position: int = Field(...)
    visible_mutation_ids: list[UUID] = Field(default_factory=list)
    active_entry_ids: list[UUID] = Field(default_factory=list)
    active_section_ids: list[UUID] = Field(default_factory=list)
    ambiguity_overlay_ids: list[UUID] = Field(default_factory=list)
