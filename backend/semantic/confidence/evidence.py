"""
Evidence references for confidence edges.
"""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConfidenceEvidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    evidence_id: UUID = Field(...)
    origin_span_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    provenance_mutation_ids: list[UUID] = Field(default_factory=list)


__all__ = ["ConfidenceEvidence"]
