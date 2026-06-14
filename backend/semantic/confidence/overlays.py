"""
Overlay support for confidence visualization.
"""
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConfidenceOverlay(BaseModel):
    model_config = ConfigDict(frozen=True)

    overlay_id: UUID = Field(...)
    affected_entry_ids: list[UUID] = Field(default_factory=list)
    overlay_type: str = Field(...)
    description: str = Field(default="")


__all__ = ["ConfidenceOverlay"]
