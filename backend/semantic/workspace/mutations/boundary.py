"""
Boundary adjustment mutation — correct entry span range boundaries

Purpose:
- Correct boundary misalignment
- Adjust span ownership
"""

from uuid import UUID

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class BoundaryAdjustmentMutation(SemanticMutation):
    """
    Adjust entry boundary (span range).
    
    Purpose:
    - Correct boundary misalignment
    - Adjust span ownership
    
    Properties:
    - Local region only
    - Preserve original provenance
    - Deterministic ordering
    
    Invariant I.8: Provenance Preservation
    - Original spans preserved
    - Boundary change is explicit
    - Provenance reference maintained
    """

    mutation_type: MutationType = Field(default=MutationType.ADJUST_BOUNDARY)

    # Boundary adjustment
    entry_id: UUID = Field(description="Entry whose boundary is adjusted")
    old_boundary_start_span_id: UUID = Field(description="Previous start span ID")
    old_boundary_end_span_id: UUID = Field(description="Previous end span ID")
    new_boundary_start_span_id: UUID = Field(description="New start span ID")
    new_boundary_end_span_id: UUID = Field(description="New end span ID")
