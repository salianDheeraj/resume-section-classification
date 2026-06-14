"""
Split workflow - localized entry decomposition.
"""
from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.models import SemanticWorkspace, DirtyRegion
from backend.semantic.workspace.enums import DirtyRegionType, MutationType
from .operation_events import SplitApplied, SplitRejected, SplitRequested
from .operation_validation import OperationValidator


class SplitMutation(BaseModel):
    model_config = ConfigDict(frozen=True)

    mutation_id: UUID = Field(...)
    mutation_type: MutationType = Field(default=MutationType.SPLIT_ENTRY)
    workspace_id: UUID = Field(...)
    original_entry_id: UUID = Field(...)
    left_child_id: UUID = Field(...)
    right_child_id: UUID = Field(...)
    applied_at_cursor: int = Field(...)
    reason: str = Field(default="")
    created_at: datetime = Field(default_factory=datetime.now)


class SplitWorkflow:
    def __init__(self):
        pass

    def split_entry(self, workspace: SemanticWorkspace, entry_id: UUID, split_after_span_id: UUID, reason: str | None = None):
        events = []
        try:
            req = SplitRequested(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                entry_id=entry_id,
                split_after_span_id=split_after_span_id,
                reason=reason or "",
            )
            events.append(req)

            validator = OperationValidator(workspace)
            validator.validate_split(entry_id, split_after_span_id)

            left_id = uuid4()
            right_id = uuid4()

            mutation = SplitMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                original_entry_id=entry_id,
                left_child_id=left_id,
                right_child_id=right_id,
                applied_at_cursor=workspace.mutation_cursor,
                reason=reason or "",
            )

            # Create dirty region for affected entries (original replaced by children)
            dirty_region = DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.ENTRY,
                affected_entry_ids=[left_id, right_id],
                affected_section_ids=[],
                reason=f"Split entry {entry_id}",
                created_at=datetime.now(),
            )

            new_mutation_ids = workspace.mutation_ids + [mutation.mutation_id]
            new_dirty_regions = workspace.dirty_regions + [dirty_region]

            # Replace original entry with left,right at same index
            entries = list(workspace.current_entry_ids)
            idx = entries.index(entry_id)
            entries[idx:idx+1] = [left_id, right_id]

            updated_workspace = SemanticWorkspace(
                workspace_id=workspace.workspace_id,
                document_id=workspace.document_id,
                base_isr_id=workspace.base_isr_id,
                evidence_document_id=workspace.evidence_document_id,
                current_entry_ids=entries,
                current_section_ids=workspace.current_section_ids,
                mutation_ids=new_mutation_ids,
                dirty_regions=new_dirty_regions,
                mutation_cursor=workspace.mutation_cursor + 1,
                review_flags=workspace.review_flags,
            )

            applied = SplitApplied(
                event_id=uuid4(),
                workspace_id=updated_workspace.workspace_id,
                entry_id=entry_id,
                left_child_id=left_id,
                right_child_id=right_id,
                mutation_id=mutation.mutation_id,
                mutation_cursor=updated_workspace.mutation_cursor - 1,
                dirty_region_ids=[dirty_region.region_id],
                provenance_chain=[],
            )
            events.append(applied)

            return {
                "success": True,
                "mutation_id": mutation.mutation_id,
                "workspace": updated_workspace,
                "events": events,
            }

        except OperationValidator.OperationValidationError as e:
            rej = SplitRejected(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                entry_id=entry_id,
                split_after_span_id=split_after_span_id,
                rejection_reason=str(e),
                validation_errors=[str(e)],
            )
            events.append(rej)
            return {"success": False, "error": str(e), "events": events}

        except Exception as e:
            return {"success": False, "error": str(e), "events": events}
