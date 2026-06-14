"""
Resolve ambiguity mutation — select from ambiguous candidate interpretations

Purpose:
- Reduce semantic ambiguity
- Make explicit choice from alternatives
- Record discarded candidates for audit
"""

from uuid import UUID

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class ResolveAmbiguityMutation(SemanticMutation):
    """
    Resolve semantic ambiguity.
    
    Purpose:
    - Select from ambiguous candidate interpretations
    - Discard alternatives
    - Reduce ambiguity flag count
    
    Properties:
    - Selection is explicit user choice
    - Alternatives are recorded (for audit)
    - Deterministic ordering
    
    Invariant I.6: Ambiguity Honesty
    - Ambiguity resolution is explicit
    - Discarded candidates are preserved (for replay)
    - Confidence impact recorded
    """

    mutation_type: MutationType = Field(default=MutationType.RESOLVE_AMBIGUITY)

    # Ambiguity resolution
    ambiguity_id: UUID = Field(description="ID of ambiguity being resolved")
    selected_resolution: str = Field(description="Selected interpretation")
    discarded_candidates: list[str] = Field(
        default_factory=list,
        description="Alternative interpretations discarded",
    )
    resolution_confidence: float = Field(
        default=0.8, description="User confidence in resolution [0.0-1.0]"
    )
