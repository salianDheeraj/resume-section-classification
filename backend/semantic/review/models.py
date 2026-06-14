"""
Human review escalation models.

Escalations are immutable, replay-safe observability artifacts.
They identify unsafe states and require human intervention.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReviewSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewStatus(str, Enum):
    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    REJECTED = "rejected"


class HumanReviewEscalation(BaseModel):
    """Immutable review escalation artifact."""

    model_config = ConfigDict(frozen=True)

    escalation_id: UUID = Field(..., description="Unique escalation ID")
    workspace_id: UUID = Field(..., description="Workspace this escalation belongs to")
    escalation_type: str = Field(..., description="Explicit escalation source/type")
    severity: ReviewSeverity = Field(..., description="Escalation severity")
    status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="Current review status")
    affected_entry_ids: list[UUID] = Field(default_factory=list)
    affected_section_ids: list[UUID] = Field(default_factory=list)
    related_ambiguity_overlay_ids: list[UUID] = Field(default_factory=list)
    related_confidence_edge_ids: list[UUID] = Field(default_factory=list)
    triggering_mutation_ids: list[UUID] = Field(default_factory=list)
    escalation_reason: str = Field(..., description="Human-readable escalation reason")
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=datetime.now)
