"""
Relabel workflow - bounded semantic relabel correction.

Purpose:
- bounded semantic relabel correction
- replay-safe label mutation
- localized recompute trigger

Relabel MUST:
- create RelabelMutation only
- preserve entry identity
- preserve provenance chain
- preserve entry geometry
- preserve entry ownership

Relabel MUST NOT:
- split entries
- merge entries
- reinterpret neighboring entries
- globally relabel sections
- trigger ontology propagation
"""

from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.models import SemanticWorkspace, DirtyRegion
from backend.semantic.workspace.enums import DirtyRegionType, MutationType

from .relabel_events import RelabelApplied, RelabelRejected, RelabelRequested
from .relabel_projection import RelabelProjection
from .relabel_validation import RelabelValidationError, RelabelValidator


class WorkspaceMutationResult(BaseModel):
    """Result of workspace mutation operation"""

    model_config = ConfigDict(frozen=True)

    success: bool = Field(..., description="Whether mutation succeeded")
    mutation_id: UUID | None = Field(default=None, description="Created mutation ID")
    workspace: SemanticWorkspace | None = Field(
        default=None, description="Updated workspace"
    )
    event_log: list[BaseModel] = Field(
        default_factory=list, description="Immutable event records"
    )
    error_message: str | None = Field(default=None, description="Error details if failed")


class RelabelMutation(BaseModel):
    """Immutable relabel mutation record"""

    model_config = ConfigDict(frozen=True)

    mutation_id: UUID = Field(..., description="Unique mutation ID")
    mutation_type: MutationType = Field(default=MutationType.RELABEL_ENTRY)
    workspace_id: UUID = Field(..., description="Workspace ID")

    entry_id: UUID = Field(..., description="Relabeled entry")
    previous_label: str | None = Field(..., description="Label before relabel")
    new_label: str = Field(..., description="Label after relabel")

    applied_at_cursor: int = Field(..., description="Cursor position when applied")
    reason: str = Field(default="", description="Reason for relabel")

    dirty_region_ids: list[UUID] = Field(
        default_factory=list, description="Dirty regions created"
    )

    created_at: datetime = Field(default_factory=datetime.now)


class RelabelWorkflow:
    """
    Relabel workflow - bounded semantic relabel correction.
    
    Invariants:
    - Preserves entry IDs
    - Preserves provenance chain
    - Preserves entry geometry
    - Deterministic and replay-safe
    - FAIL HARD on validation
    """

    def __init__(self):
        """Initialize relabel workflow"""
        pass

    def relabel_entry(
        self,
        workspace: SemanticWorkspace,
        entry_id: UUID,
        new_label: str,
        reason: str | None = None,
    ) -> WorkspaceMutationResult:
        """
        Relabel entry with validation and localized recompute.
        
        Args:
            workspace: SemanticWorkspace to mutate
            entry_id: Entry to relabel
            new_label: New label for entry
            reason: Optional reason for relabel
            
        Returns:
            WorkspaceMutationResult with mutation or error
        """
        events = []
        
        try:
            # 1. Create request event
            request_event = RelabelRequested(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                entry_id=entry_id,
                current_label=None,  # Phase 1: entries don't have labels
                requested_label=new_label,
                reason=reason or "",
            )
            events.append(request_event)

            # 2. Validate relabel operation
            validator = RelabelValidator(workspace)
            validator.validate_relabel(entry_id, new_label)

            # 3. Check for redundancy
            if validator.is_relabel_redundant(entry_id, new_label):
                return WorkspaceMutationResult(
                    success=False,
                    error_message="Relabel is redundant (label already set)",
                    event_log=events,
                )

            # 4. Create mutation record
            mutation = RelabelMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                entry_id=entry_id,
                previous_label=validator.get_current_label(entry_id),
                new_label=new_label,
                applied_at_cursor=workspace.mutation_cursor,
                reason=reason or "",
            )

            # 5. Create dirty region for localized recompute
            projection = RelabelProjection(workspace)
            affected_scope = projection.compute_affected_scope(entry_id)

            dirty_region = DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.ENTRY,
                affected_entry_ids=sorted(list(affected_scope)),
                affected_section_ids=[],
                reason=f"Relabel entry {entry_id}",
                created_at=datetime.now(),
            )

            # 6. Update workspace
            new_mutation_ids = workspace.mutation_ids + [mutation.mutation_id]
            new_dirty_regions = workspace.dirty_regions + [dirty_region]

            updated_workspace = SemanticWorkspace(
                workspace_id=workspace.workspace_id,
                document_id=workspace.document_id,
                base_isr_id=workspace.base_isr_id,
                evidence_document_id=workspace.evidence_document_id,
                current_entry_ids=workspace.current_entry_ids,
                current_section_ids=workspace.current_section_ids,
                mutation_ids=new_mutation_ids,
                dirty_regions=new_dirty_regions,
                mutation_cursor=workspace.mutation_cursor + 1,
                review_flags=workspace.review_flags,
            )

            # 7. Create applied event
            applied_event = RelabelApplied(
                event_id=uuid4(),
                workspace_id=updated_workspace.workspace_id,
                entry_id=entry_id,
                previous_label=mutation.previous_label,
                new_label=new_label,
                mutation_id=mutation.mutation_id,
                mutation_cursor=updated_workspace.mutation_cursor - 1,
                dirty_region_ids=[dirty_region.region_id],
                affected_entry_count=len(affected_scope),
                provenance_chain=[],  # Would include ancestry in full implementation
            )
            events.append(applied_event)

            return WorkspaceMutationResult(
                success=True,
                mutation_id=mutation.mutation_id,
                workspace=updated_workspace,
                event_log=events,
            )

        except RelabelValidationError as e:
            # Create rejection event
            rejection_event = RelabelRejected(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                entry_id=entry_id,
                requested_label=new_label,
                rejection_reason=str(e),
                validation_errors=[str(e)],
            )
            events.append(rejection_event)

            return WorkspaceMutationResult(
                success=False,
                error_message=str(e),
                event_log=events,
            )
        except Exception as e:
            return WorkspaceMutationResult(
                success=False,
                error_message=f"Unexpected error: {str(e)}",
                event_log=events,
            )

    def can_relabel_entry(self, workspace: SemanticWorkspace, entry_id: UUID) -> bool:
        """
        Check if entry can be relabeled (exists in workspace).
        
        Args:
            workspace: SemanticWorkspace context
            entry_id: Entry to check
            
        Returns:
            True if entry exists and can be relabeled
        """
        return entry_id in workspace.current_entry_ids

    def get_relabel_scope(self, workspace: SemanticWorkspace, entry_id: UUID) -> set[UUID]:
        """
        Get bounded scope affected by relabel.
        
        Args:
            workspace: SemanticWorkspace context
            entry_id: Entry being relabeled
            
        Returns:
            Set of entry IDs affected by relabel
        """
        projection = RelabelProjection(workspace)
        return projection.compute_affected_scope(entry_id)
