from __future__ import annotations

import uuid
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

# Stable deterministic UUID namespace for entries
ENTRY_NAMESPACE = uuid.UUID("7a6b5c4d-3e2f-5e3a-8f9c-3d4b6f8a2c1b")

class SemanticEntry(BaseModel):
    """
    Primary operational semantic object representing a career, project, or education entry.
    All rewrite actions, feedback, and alignment anchor at this level.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    entry_type: str  # e.g., "experience", "education", "project", "certification", "achievement"
    title: str | None = None
    organization: str | None = None
    date_range: str | None = None
    location: str | None = None
    fragment_ids: list[UUID] = Field(default_factory=list)
    section_candidates: list[dict] = Field(default_factory=list)  # e.g., [{"label": "Experience", "confidence": 0.9}]
    confidence: float = 1.0
    provenance: dict = Field(default_factory=dict)

    @classmethod
    def generate_stable_id(cls, entry_type: str, title: str | None, organization: str | None, page_index: int) -> UUID:
        """
        Generate deterministic stable UUID derived from entry semantic key fields.
        """
        norm_title = (title or "").strip().lower()
        norm_org = (organization or "").strip().lower()
        content_key = f"{entry_type}:{norm_title}:{norm_org}:{page_index}"
        return uuid.uuid5(ENTRY_NAMESPACE, content_key)
