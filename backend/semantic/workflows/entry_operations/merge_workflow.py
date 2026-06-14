"""
Merge workflow - localized semantic merge correction.
"""
from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.models import SemanticWorkspace, DirtyRegion
from backend.semantic.workspace.enums import DirtyRegionType, MutationType
from .operation_events import MergeApplied, MergeRejected, MergeRequested
from .operation_validation import OperationValidator


class MergeMutation(BaseModel):
    model_config = ConfigDict(frozen=True)

    mutation_id: UUID = Field(...)
    mutation_type: MutationType = Field(default=MutationType.MERGE_ENTRIES)
    workspace_id: UUID = Field(...)
    source_entry_ids: list[UUID] = Field(...)
    merged_entry_id: UUID = Field(...)
    applied_at_cursor: int = Field(...)
    reason: str = Field(default="")
    created_at: datetime = Field(default_factory=datetime.now)


class MergeWorkflow:
    def __init__(self):
        pass

    def merge_entries(self, workspace: SemanticWorkspace, source_entry_ids: list[UUID], reason: str | None = None):
        events = []
        try:
            req = MergeRequested(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                source_entry_ids=source_entry_ids,
                reason=reason or "",
            )
            events.append(req)

            validator = OperationValidator(workspace)
            validator.validate_merge(source_entry_ids)

            merged_id = uuid4()

            mutation = MergeMutation(
                mutation_id=uuid4(),
                workspace_id=workspace.workspace_id,
                source_entry_ids=source_entry_ids,
                merged_entry_id=merged_id,
                applied_at_cursor=workspace.mutation_cursor,
                reason=reason or "",
            )

            # Create dirty region covering source entries
            dirty_region = DirtyRegion(
                region_id=uuid4(),
                region_type=DirtyRegionType.ENTRY,
                affected_entry_ids=source_entry_ids,
                affected_section_ids=[],
                reason=f"Merge entries {source_entry_ids}",
                created_at=datetime.now(),
            )

            new_mutation_ids = workspace.mutation_ids + [mutation.mutation_id]
            new_dirty_regions = workspace.dirty_regions + [dirty_region]

            # Replace source entries with merged_id at minimal index
            entries = list(workspace.current_entry_ids)
            indices = [entries.index(e) for e in source_entry_ids]
            start = min(indices)
            end = max(indices)
            entries[start:end+1] = [merged_id]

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

            applied = MergeApplied(
                event_id=uuid4(),
                workspace_id=updated_workspace.workspace_id,
                source_entry_ids=source_entry_ids,
                merged_entry_id=merged_id,
                mutation_id=mutation.mutation_id,
                mutation_cursor=updated_workspace.mutation_cursor - 1,
                dirty_region_ids=[dirty_region.region_id],
                provenance_chain=[],
            )
            events.append(applied)

            return {"success": True, "mutation_id": mutation.mutation_id, "workspace": updated_workspace, "events": events}

        except OperationValidator.OperationValidationError as e:
            rej = MergeRejected(
                event_id=uuid4(),
                workspace_id=workspace.workspace_id,
                source_entry_ids=source_entry_ids,
                rejection_reason=str(e),
                validation_errors=[str(e)],
            )
            events.append(rej)
            return {"success": False, "error": str(e), "events": events}
        except Exception as e:
            return {"success": False, "error": str(e), "events": events}
