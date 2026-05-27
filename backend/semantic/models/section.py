from __future__ import annotations

import uuid
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

# Stable deterministic UUID namespace for sections
SECTION_NAMESPACE = uuid.UUID("8f9c7a6b-5c4d-3e2f-2c1b-3d4b6f8a5e3a")

class SemanticSection(BaseModel):
    """
    Coarse organizational label grouping multiple semantic entries.
    Non-authoritative and probabilistic.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    label: str
    confidence: float = 1.0
    entry_ids: list[UUID] = Field(default_factory=list)
    candidate_labels: list[dict] = Field(default_factory=list)  # list of label candidate dictionaries

    @classmethod
    def generate_stable_id(cls, label: str, index: int) -> UUID:
        """
        Generate deterministic stable UUID for a section.
        """
        content_key = f"{label.strip().lower()}:{index}"
        return uuid.uuid5(SECTION_NAMESPACE, content_key)
