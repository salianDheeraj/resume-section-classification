from __future__ import annotations

from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from backend.models.entities import BoundingBox

class EvidenceSpan(BaseModel):
    """
    Primary evidence provenance element. 
    Represents a deterministic projection of raw extraction block.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    page: int
    bbox: BoundingBox
    text: str
    reading_order_index: int
    extraction_source: str = "pymupdf"
    extraction_confidence: float = 1.0
    provenance: dict = Field(default_factory=dict)

class EvidenceDocument(BaseModel):
    """
    Container for all evidence spans extracted from a document.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    document_id: str
    spans: list[EvidenceSpan] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
