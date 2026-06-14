"""
Relabel entry mutation — user-driven semantic label correction

Purpose:
- Correct semantic entry label
- Override parser proposal
- Add confidence override
- Add ambiguity notes
"""

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class RelabelMutation(SemanticMutation):
    """
    User-driven entry relabeling mutation.
    
    Purpose:
    - Correct semantic entry label
    - Override parser proposal
    - Add confidence override
    - Add ambiguity notes
    
    Properties:
    - Local only (single entry relabel)
    - No ontology inference
    - Explicit user-driven only
    - Preserves provenance
    
    Invariant I.7: Human Correction Priority
    - Relabel overrides parser output
    - Relabel is deterministic and replayable
    """

    mutation_type: MutationType = Field(default=MutationType.RELABEL)

    # Labels
    old_label: str = Field(description="Previous entry label")
    new_label: str = Field(description="New entry label")

    # Optional confidence boost
    confidence_override: float | None = Field(
        default=None,
        description="User confidence override [0.0-1.0] (optional)",
    )

    # Optional ambiguity note
    ambiguity_note: str | None = Field(
        default=None, description="User note about ambiguity (optional)"
    )
