"""
Base mutation schema — append-only semantic correction artifact

Core principle:
- Mutations are durable, immutable after creation
- Mutations are deterministic and replayable
- Mutations preserve provenance
- Mutations reference only (no embedded semantic objects)
- No embedded parser outputs or semantic objects
"""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MutationType(str, Enum):
    """Enumeration of mutation types"""

    RELABEL = "relabel"
    SPLIT_ENTRY = "split_entry"
    MERGE_ENTRIES = "merge_entries"
    ADJUST_BOUNDARY = "adjust_boundary"
    RESOLVE_AMBIGUITY = "resolve_ambiguity"
    REVIEW_FLAG = "review_flag"


class SemanticMutation(BaseModel):
    """
    Base append-only semantic correction artifact.
    
    Purpose:
    - Immutable semantic correction record
    - Replay-safe
    - Deterministic
    - Provenance-preserving
    
    Properties:
    - Immutable (frozen=False but treated as immutable)
    - Append-only (never modified after creation)
    - References-only (no embedded semantic objects)
    - Deterministic serialization
    
    Invariant I.7: Human Correction Priority
    - Mutations are the only way to correct semantic state
    - Mutations are never modified after creation
    - Mutations are ordered deterministically
    """

    model_config = ConfigDict(
        json_schema_extra={
            "description": (
                "Semantic mutation: append-only correction artifact. "
                "Immutable after creation, deterministic, replayable."
            )
        }
    )

    # Identity
    mutation_id: UUID = Field(description="Unique mutation ID")
    workspace_id: UUID = Field(description="Workspace this mutation affects")

    # Type
    mutation_type: MutationType = Field(description="Type of mutation")

    # Provenance
    created_by: str = Field(description="User/system that created mutation")
    created_at: datetime = Field(description="When mutation was created")

    # Targets
    target_entry_ids: list[UUID] = Field(
        default_factory=list,
        description="Entry IDs directly affected by this mutation (sorted)",
    )
    target_section_ids: list[UUID] = Field(
        default_factory=list,
        description="Section IDs directly affected by this mutation (sorted)",
    )

    # Metadata
    reason: str | None = Field(
        default=None, description="Human-readable reason for mutation"
    )

    # Provenance reference
    provenance_reference_ids: list[UUID] = Field(
        default_factory=list,
        description="IDs of provenance records (EvidenceSpans, etc.)",
    )

    # Schema version
    mutation_version: str = Field(
        default="1.0", description="Schema version of this mutation"
    )

    def __hash__(self) -> int:
        """Enable use in sets"""
        return hash(self.mutation_id)

    def __eq__(self, other: object) -> bool:
        """Deterministic equality"""
        if not isinstance(other, SemanticMutation):
            return False
        return self.mutation_id == other.mutation_id
