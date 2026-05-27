from __future__ import annotations

from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.models.fragment import SemanticFragment
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.section import SemanticSection
from backend.semantic.models.suggestion import Suggestion

class ResumeISR(BaseModel):
    """
    Central Intermediate Semantic Representation of a reconstructed resume.
    Cleanly decouples downstream semantic operations from geometric extraction pipelines.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    document_id: str
    sections: list[SemanticSection] = Field(default_factory=list)
    entries: list[SemanticEntry] = Field(default_factory=list)
    fragments: list[SemanticFragment] = Field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    provenance: dict = Field(default_factory=dict)
    metadata: dict = Field(default_factory=dict)
