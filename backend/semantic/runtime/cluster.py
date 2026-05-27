from __future__ import annotations

import uuid
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

class RuntimeContinuationCluster(BaseModel):
    """
    Ephemeral runtime grouping of EvidenceSpans assembled via stateful momentum
    and refined using visual containment scoring. Used for visual projection
    overlays and debugging without mutating the immutable extraction truth.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    cluster_id: UUID = Field(default_factory=uuid.uuid4)
    span_ids: list[UUID] = Field(default_factory=list)
    momentum_score: float = 0.0
    continuation_confidence: float = 0.0
    runtime_metadata: dict = Field(default_factory=dict)
