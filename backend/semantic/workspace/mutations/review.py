"""
Review flag mutation — mark entries/sections for human review

Purpose:
- Flag uncertain semantic regions
- Request expert review
- Escalate ambiguity
"""

from pydantic import Field

from backend.semantic.workspace.mutations.base import MutationType, SemanticMutation


class ReviewFlagMutation(SemanticMutation):
    """
    Flag entry/section for human review.
    
    Purpose:
    - Mark uncertain semantic regions
    - Request expert review
    - Escalate ambiguity
    
    Properties:
    - Optional (user may flag or unflag)
    - Deterministic ordering
    - Reason is explicit
    
    Invariant I.1-I.9: Transparency
    - Review flags are visible
    - Review reason is explicit
    - Flagging is non-destructive
    """

    mutation_type: MutationType = Field(default=MutationType.REVIEW_FLAG)

    # Review flag
    review_type: str = Field(
        description="Type of review needed (ambiguity, low_confidence, etc.)"
    )
    review_reason: str = Field(description="Human-readable reason for flag")
    severity: str = Field(
        default="medium",
        description="Severity level (low, medium, high)",
    )
