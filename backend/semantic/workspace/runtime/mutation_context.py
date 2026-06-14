"""
Mutation context — immutable runtime execution environment

Purpose:
- Immutable snapshot of execution context during mutation application
- Provides bounded semantic information for handlers
- Preserves determinism and replayability
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.models import (
    RecomputeScope,
    SemanticWorkspace,
)
from backend.semantic.workspace.mutations.base import SemanticMutation


class MutationContext(BaseModel):
    """
    Immutable runtime context for mutation application.
    
    Purpose:
    - Provide handlers with bounded semantic information
    - Preserve determinism
    - Enable audit trail
    
    Properties:
    - Frozen/immutable
    - References only (no embedded objects)
    - Deterministic
    """

    model_config = ConfigDict(frozen=True)

    # Execution state
    context_id: UUID = Field(description="Unique context ID")
    execution_timestamp: datetime = Field(description="When execution started")

    # Workspace snapshot (references only)
    workspace_id: UUID = Field(description="Workspace being mutated")
    mutation_cursor: int = Field(description="Cursor position before mutation")

    # Current mutation
    mutation_id: UUID = Field(description="Mutation being applied")
    mutation_type: str = Field(description="Type of mutation")

    # Affected regions (bounded)
    affected_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entry IDs affected (sorted)"
    )
    affected_section_ids: list[UUID] = Field(
        default_factory=list, description="Section IDs affected (sorted)"
    )

    # Bounded recompute scope (if known)
    recompute_scope_id: UUID | None = Field(
        default=None, description="Recompute scope ID (optional)"
    )
    estimated_recompute_count: int = Field(
        default=0, description="Estimated entities to recompute"
    )

    # Execution metadata
    handler_name: str | None = Field(
        default=None, description="Handler processing mutation"
    )
    success: bool = Field(default=True, description="Execution successful")
    error_message: str | None = Field(default=None, description="Error if failed")

    def is_bounded(self) -> bool:
        """Verify context is bounded (not full document)"""
        return len(self.affected_entry_ids) <= 100 and self.estimated_recompute_count <= 200
