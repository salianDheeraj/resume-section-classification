"""
Events for split/merge workflows.

Immutable, append-only, deterministic.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SplitRequested(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    entry_id: UUID = Field(...)
    split_after_span_id: UUID = Field(...)
    reason: str = Field(default="")
    requested_by: str = Field(default="system")
    requested_at: datetime = Field(default_factory=datetime.now)


class SplitApplied(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    entry_id: UUID = Field(...)
    left_child_id: UUID = Field(...)
    right_child_id: UUID = Field(...)
    mutation_id: UUID = Field(...)
    mutation_cursor: int = Field(...)
    dirty_region_ids: list[UUID] = Field(default_factory=list)
    provenance_chain: list[UUID] = Field(default_factory=list)
    applied_at: datetime = Field(default_factory=datetime.now)


class SplitRejected(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    entry_id: UUID = Field(...)
    split_after_span_id: UUID = Field(...)
    rejection_reason: str = Field(...)
    validation_errors: list[str] = Field(default_factory=list)
    rejected_at: datetime = Field(default_factory=datetime.now)


class MergeRequested(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    source_entry_ids: list[UUID] = Field(...)
    reason: str = Field(default="")
    requested_by: str = Field(default="system")
    requested_at: datetime = Field(default_factory=datetime.now)


class MergeApplied(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    source_entry_ids: list[UUID] = Field(...)
    merged_entry_id: UUID = Field(...)
    mutation_id: UUID = Field(...)
    mutation_cursor: int = Field(...)
    dirty_region_ids: list[UUID] = Field(default_factory=list)
    provenance_chain: list[UUID] = Field(default_factory=list)
    applied_at: datetime = Field(default_factory=datetime.now)


class MergeRejected(BaseModel):
    model_config = ConfigDict(frozen=True)
    event_id: UUID = Field(...)
    workspace_id: UUID = Field(...)
    source_entry_ids: list[UUID] = Field(...)
    rejection_reason: str = Field(...)
    validation_errors: list[str] = Field(default_factory=list)
    rejected_at: datetime = Field(default_factory=datetime.now)
