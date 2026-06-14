"""
Split entry mutation — divide over-merged entry into two semantic units

Purpose:
- Correct over-merged entry
- Create two semantic units from one
- Local split only
"""

from uuid import UUID

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class SplitEntryMutation(SemanticMutation):
    """
    Split entry into two entries.
    
    Purpose:
    - Correct over-merged entry
    - Create two semantic units from one
    - Local split only
    
    Properties:
    - Source entry must have at least 2 spans
    - Split boundary must be valid
    - Generated entry IDs must be new
    - No recursive split propagation
    - Deterministic ordering
    
    Invariant I.3: Localized Recomputation
    - Split affects only local region
    - No global reconstruction
    - No cascade effects
    """

    mutation_type: MutationType = Field(default=MutationType.SPLIT_ENTRY)

    # Split parameters
    source_entry_id: UUID = Field(description="Entry to split")
    split_after_span_id: UUID = Field(description="Span ID after which to split")

    # Results
    generated_entry_ids: list[UUID] = Field(
        default_factory=list,
        description="IDs of new entries created (sorted)",
    )
