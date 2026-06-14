"""
Merge entries mutation — combine fragmented semantic units

Purpose:
- Correct over-split entry
- Combine fragmented semantic units into one
"""

from uuid import UUID

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class MergeEntryMutation(SemanticMutation):
    """
    Merge multiple entries into one.
    
    Purpose:
    - Correct over-split entry
    - Combine fragmented semantic units
    
    Properties:
    - Entries must be adjacent
    - No cross-section merge
    - Preserve ancestry
    - Deterministic ordering
    
    Invariant I.3: Localized Recomputation
    - Merge affects only local entries
    - No section boundary changes
    - No global reconstruction
    """

    mutation_type: MutationType = Field(default=MutationType.MERGE_ENTRIES)

    # Merge parameters
    source_entry_ids: list[UUID] = Field(
        description="Entry IDs to merge (sorted, must be adjacent)"
    )
    merged_entry_id: UUID = Field(description="ID of resulting merged entry")
