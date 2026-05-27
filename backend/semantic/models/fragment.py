from __future__ import annotations

import uuid
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

# Stable deterministic UUID namespace for fragments
FRAGMENT_NAMESPACE = uuid.UUID("3d4b6f8a-2c1b-5e3a-8f9c-7a6b5c4d3e2f")

class SemanticFragment(BaseModel):
    """
    Atomic semantic unit (bullet point, technology tag, responsibility clause).
    All semantic intelligence is anchored here.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    fragment_type: str  # e.g., "bullet", "metric", "technology", "achievement", "responsibility"
    text: str
    evidence_span_ids: list[UUID] = Field(default_factory=list)
    confidence: float = 1.0
    semantic_embedding_id: str | None = None

    @classmethod
    def generate_stable_id(cls, fragment_type: str, text: str, page_index: int) -> UUID:
        """
        Generate deterministic UUID based on content to guarantee identity stability.
        """
        content_key = f"{fragment_type}:{text.strip().lower()}:{page_index}"
        return uuid.uuid5(FRAGMENT_NAMESPACE, content_key)
