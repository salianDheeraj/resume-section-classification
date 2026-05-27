from __future__ import annotations

from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

class Provenance(BaseModel):
    """
    Provenance tracking model for auditability.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    evidence_span_ids: list[UUID] = Field(default_factory=list)
    parser_version: str
    model_version: str = "1.0.0"
    confidence_breakdown: dict = Field(default_factory=dict)
    reconstruction_path: list[str] = Field(default_factory=list)
