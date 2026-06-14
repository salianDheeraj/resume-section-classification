"""
Mutation timeline events.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TimelineEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: UUID = Field(...)
    mutation_id: UUID = Field(...)
    event_type: str = Field(...)
    affected_entry_ids: list[UUID] = Field(default_factory=list)
    affected_section_ids: list[UUID] = Field(default_factory=list)
    replay_cursor_position: int = Field(...)
    timestamp: datetime = Field(default_factory=datetime.now)
