"""
Immutable events for relabel workflow.

Events are append-only, deterministic, and replay-safe.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RelabelRequested(BaseModel):
    """Event: Relabel operation requested"""

    model_config = ConfigDict(frozen=True)

    event_id: UUID = Field(..., description="Unique event ID")
    workspace_id: UUID = Field(..., description="Workspace being mutated")
    entry_id: UUID = Field(..., description="Entry to relabel")
    current_label: str | None = Field(..., description="Current label before relabel")
    requested_label: str = Field(..., description="Requested new label")
    reason: str = Field(default="", description="Human reason for relabel")
    requested_by: str = Field(default="system", description="Who requested relabel")
    requested_at: datetime = Field(default_factory=datetime.now, description="Request timestamp")


class RelabelApplied(BaseModel):
    """Event: Relabel mutation successfully applied"""

    model_config = ConfigDict(frozen=True)

    event_id: UUID = Field(..., description="Unique event ID")
    workspace_id: UUID = Field(..., description="Workspace after mutation")
    entry_id: UUID = Field(..., description="Relabeled entry")
    previous_label: str | None = Field(..., description="Label before mutation")
    new_label: str = Field(..., description="Label after mutation")
    mutation_id: UUID = Field(..., description="Created mutation ID")
    mutation_cursor: int = Field(..., description="Cursor position of mutation")
    dirty_region_ids: list[UUID] = Field(
        default_factory=list, description="Dirty regions created"
    )
    affected_entry_count: int = Field(..., description="Entries in dirty regions")
    provenance_chain: list[UUID] = Field(
        default_factory=list, description="Mutation ancestry chain"
    )
    applied_at: datetime = Field(default_factory=datetime.now, description="Application timestamp")


class RelabelRejected(BaseModel):
    """Event: Relabel validation failed"""

    model_config = ConfigDict(frozen=True)

    event_id: UUID = Field(..., description="Unique event ID")
    workspace_id: UUID = Field(..., description="Workspace context")
    entry_id: UUID = Field(..., description="Entry that would be relabeled")
    requested_label: str = Field(..., description="Requested label")
    rejection_reason: str = Field(..., description="Why validation failed")
    validation_errors: list[str] = Field(
        default_factory=list, description="Detailed validation errors"
    )
    rejected_at: datetime = Field(default_factory=datetime.now, description="Rejection timestamp")
