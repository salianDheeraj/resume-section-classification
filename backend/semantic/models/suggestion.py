from __future__ import annotations

import uuid
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

# Stable deterministic UUID namespace for suggestions
SUGGESTION_NAMESPACE = uuid.UUID("2c1b3d4b-6f8a-5e3a-8f9c-7a6b5c4d3e2f")

class Suggestion(BaseModel):
    """
    User-actionable rewrite suggestion directly targeted at a SemanticFragment.
    Allows pixel-perfect highlight updates and deterministic revision tracing.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    id: UUID
    suggestion_type: str  # e.g., "impact", "clarity", "grammar", "jd_alignment"
    target_fragment_id: UUID
    original_text: str
    suggested_text: str
    rationale: str
    confidence: float = 1.0
    provenance: dict = Field(default_factory=dict)

    @classmethod
    def generate_stable_id(cls, fragment_id: UUID, suggestion_type: str, suggested_text: str) -> UUID:
        """
        Generate deterministic stable UUID for a suggestion.
        """
        content_key = f"{fragment_id}:{suggestion_type}:{suggested_text.strip().lower()}"
        return uuid.uuid5(SUGGESTION_NAMESPACE, content_key)
