"""
Workspace models — immutable semantic working state

Core principle:
- SemanticWorkspace is mutable (holds working state)
- References to base artifacts are immutable
- Mutations are appended only (never modified)
- Derived state is reconstructible from (base + mutations)
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.enums import (
    DirtyRegionType,
    MutationType,
    ProjectionState,
    RecomputeLevel,
    ReviewState,
    WorkspaceState,
)


class DirtyRegion(BaseModel):
    """
    Represents a localized region invalidated by a mutation.
    
    Used to track which portions of semantic state require recomputation
    after a user correction is applied.
    
    Properties:
    - Immutable (frozen=False for workspace to track changes, but this model is POD)
    - Deterministic (no runtime state, no callables)
    - References only (no inline semantic objects)
    """

    region_id: UUID = Field(description="Unique region ID")
    region_type: DirtyRegionType = Field(description="Type of region invalidated")

    # Entity references (bounded)
    affected_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries that require recomputation"
    )
    affected_section_ids: list[UUID] = Field(
        default_factory=list, description="Sections that require recomputation"
    )
    affected_span_ids: list[UUID] = Field(
        default_factory=list, description="Evidence spans in region (for audit)"
    )

    # Provenance
    created_by_mutation_id: Optional[UUID] = Field(
        default=None, description="Mutation that triggered this dirty region"
    )
    reason: str = Field(description="Human-readable reason for invalidation")

    # Metadata
    created_at: datetime = Field(description="When region was created")

    def __hash__(self) -> int:
        """Enable use in sets for deduplication"""
        return hash((self.region_id, self.region_type, tuple(self.affected_entry_ids)))

    def __eq__(self, other: object) -> bool:
        """Deterministic equality"""
        if not isinstance(other, DirtyRegion):
            return False
        return (
            self.region_id == other.region_id
            and self.region_type == other.region_type
            and set(self.affected_entry_ids) == set(other.affected_entry_ids)
            and set(self.affected_section_ids) == set(other.affected_section_ids)
        )


class RecomputeScope(BaseModel):
    """
    Explicitly defined scope for localized recomputation.
    
    Rules (Invariant I.3: Localized Recomputation):
    - Bounded only (never full document)
    - Local only (never recursive)
    - Deterministic ordering (sorted lists)
    - No hidden state
    
    Purpose:
    - Define what needs recomputation after mutation
    - Enable efficient incremental updates
    - Prevent full-document reruns
    """

    recompute_scope_id: UUID = Field(description="Unique scope ID")

    # Bounded entity sets
    entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries to recompute (sorted)"
    )
    section_ids: list[UUID] = Field(
        default_factory=list, description="Sections to recompute (sorted)"
    )
    span_ids: list[UUID] = Field(
        default_factory=list, description="Evidence spans in scope (for reference)"
    )

    # Scope definition
    level: RecomputeLevel = Field(description="Level of recomputation")
    radius: int = Field(default=0, description="Radius of neighbor inclusion")

    # Provenance
    triggered_by_mutation_id: UUID = Field(description="Mutation creating this scope")

    # Metadata
    created_at: datetime = Field(description="When scope was created")

    def get_bounded_entry_count(self) -> int:
        """Verify scope is bounded (not full document)"""
        return len(self.entry_ids)

    def is_bounded(self, max_entries: int = 100) -> bool:
        """Verify scope doesn't exceed bounds"""
        return len(self.entry_ids) <= max_entries and len(self.section_ids) <= 20


class WorkspaceMutationResult(BaseModel):
    """
    Result of applying a mutation to semantic workspace.
    
    Purpose:
    - Deterministic output of mutation application
    - Bounded recomputation reporting
    - Upstream signaling for UI/replay
    
    Properties:
    - References only (no inline semantic objects)
    - Deterministic
    - No mutable state
    """

    applied_mutation_id: UUID = Field(description="Mutation that was applied")
    applied_at: datetime = Field(description="When mutation was applied")

    # Affected regions
    affected_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries modified by mutation (sorted)"
    )
    affected_section_ids: list[UUID] = Field(
        default_factory=list, description="Sections affected by mutation (sorted)"
    )

    # Invalidation tracking
    invalidated_regions: list[UUID] = Field(
        default_factory=list, description="DirtyRegion IDs created"
    )

    # Recomputation bounds
    recompute_scope: Optional[RecomputeScope] = Field(
        default=None, description="Explicit recomputation scope"
    )
    recompute_scope_size: int = Field(
        default=0, description="Number of entities to recompute"
    )

    # Review escalation
    requires_reprojection: bool = Field(
        default=True, description="Projection needs refresh"
    )
    requires_review: bool = Field(
        default=False, description="User review needed (ambiguity, low confidence)"
    )
    review_reason: Optional[str] = Field(
        default=None, description="Why review needed"
    )

    # Status
    success: bool = Field(default=True, description="Mutation application succeeded")
    error_message: Optional[str] = Field(default=None, description="Error if failed")

    def __hash__(self) -> int:
        """Enable use in sets"""
        return hash(self.applied_mutation_id)

    def __eq__(self, other: object) -> bool:
        """Deterministic equality"""
        if not isinstance(other, WorkspaceMutationResult):
            return False
        return self.applied_mutation_id == other.applied_mutation_id


class WorkspaceProjection(BaseModel):
    """
    Immutable snapshot of workspace semantic state for presentation.
    
    Purpose:
    - Deterministic UI rendering
    - Lightweight frontend payload
    - Inspector snapshots
    - Replay timeline views
    
    Properties:
    - Immutable (frozen=True)
    - References only
    - No duplication of semantic objects
    - Lightweight
    """

    model_config = ConfigDict(frozen=True)

    projection_id: UUID = Field(description="Unique projection ID")
    workspace_id: UUID = Field(description="Workspace this projects")

    # Visible entities (sorted)
    visible_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries visible in UI"
    )
    visible_section_ids: list[UUID] = Field(
        default_factory=list, description="Sections visible in UI"
    )

    # Special visualizations (sorted)
    ambiguous_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries with ambiguity flags"
    )
    low_confidence_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries with low confidence"
    )
    parser_uncertain_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries parser refused to classify"
    )
    requires_review_entry_ids: list[UUID] = Field(
        default_factory=list, description="Entries flagged for review"
    )

    # Overlay indices
    confidence_overlay_ids: list[UUID] = Field(
        default_factory=list, description="ConfidenceEdge IDs to render"
    )
    ambiguity_overlay_ids: list[UUID] = Field(
        default_factory=list, description="AmbiguityFlag IDs to render"
    )

    # Metadata
    generated_at: datetime = Field(description="When projection generated")
    mutation_cursor_at_generation: int = Field(
        description="Mutation count when generated"
    )

    def get_all_highlighted_entries(self) -> set[UUID]:
        """Get all entries needing special UI attention"""
        return set(
            self.ambiguous_entry_ids
            + self.low_confidence_entry_ids
            + self.parser_uncertain_entry_ids
            + self.requires_review_entry_ids
        )


class SemanticWorkspace(BaseModel):
    """
    Interactive semantic working state over immutable artifacts.
    
    Core purpose:
    - Holds working semantic state during a session
    - References immutable base ISR and evidence document
    - Tracks mutations and dirty regions
    - Remains fully reconstructable from (base_isr + mutations)
    
    Architectural constraints (Invariants I.1-I.9):
    - Evidence immutability (I.1): workspace references frozen EvidenceDocument
    - Deterministic replayability (I.2): mutations ordered deterministically
    - Localized recomputation (I.3): dirty regions bounded
    - Mutation boundaries (I.4): base ISR never modified
    - Confidence explainability (I.5): confidence not inline (reference only)
    - Ambiguity honesty (I.6): ambiguity tracked separately
    - Human correction priority (I.7): mutations append-only
    - Provenance preservation (I.8): span references maintained
    - Architectural boundedness (I.9): no recursive inference
    
    Properties:
    - Mutable (workspace itself is working state)
    - Deterministic (no hidden runtime state)
    - Reconstructible (can rebuild from immutable components)
    - Replay-safe (mutations ordered, no modification)
    - References-only (no duplication of semantic objects)
    """

    model_config = ConfigDict(
        json_schema_extra={
            "description": (
                "SemanticWorkspace: interactive working state over immutable "
                "base ISR and mutations. Remains fully reconstructable from "
                "(base_isr + ordered_mutations)."
            )
        }
    )

    # Identity
    workspace_id: UUID = Field(description="Unique workspace ID")
    document_id: UUID = Field(description="Document being worked on")

    # Immutable base references
    base_isr_id: UUID = Field(description="ID of base ResumeISR (immutable)")
    evidence_document_id: UUID = Field(
        description="ID of EvidenceDocument (immutable, frozen)"
    )

    # Mutation ordering (append-only)
    mutation_ids: list[UUID] = Field(
        default_factory=list, description="Ordered mutation IDs (sorted by sequence)"
    )
    next_mutation_sequence_index: int = Field(
        default=0, description="Next sequence index for new mutation"
    )

    # Current semantic state (references only, reconstructible)
    current_entry_ids: list[UUID] = Field(
        default_factory=list,
        description="Entry IDs in current state (sorted, after all mutations)",
    )
    current_section_ids: list[UUID] = Field(
        default_factory=list,
        description="Section IDs in current state (sorted, after all mutations)",
    )

    # Dirty region tracking (for localized recomputation)
    dirty_regions: list[DirtyRegion] = Field(
        default_factory=list, description="Regions invalidated by mutations"
    )

    # Replay support
    mutation_cursor: int = Field(
        default=0,
        description="Cursor into mutation log (for replay or undo/redo)",
    )

    # Projection state
    current_projection_id: Optional[UUID] = Field(
        default=None, description="ID of latest projection (for UI rendering)"
    )
    projection_state: ProjectionState = Field(
        default=ProjectionState.STALE, description="Is projection fresh or stale?"
    )

    # Review escalation
    requires_review: bool = Field(
        default=False,
        description="Workspace has entries flagged for human review",
    )
    review_flags: list[str] = Field(
        default_factory=list,
        description="Entry IDs or regions requiring review (sorted)",
    )

    # Workspace state
    state: WorkspaceState = Field(
        default=WorkspaceState.EMPTY, description="Current workspace state"
    )

    # Metadata
    created_at: datetime = Field(default_factory=datetime.now, description="When workspace created")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last mutation applied")
    workspace_version: str = Field(
        default="1.0", description="Workspace schema version"
    )

    def is_clean(self) -> bool:
        """Workspace is clean if no dirty regions"""
        return len(self.dirty_regions) == 0

    def is_at_head(self) -> bool:
        """Cursor at end of mutation log"""
        return self.mutation_cursor == len(self.mutation_ids)

    def get_mutation_count(self) -> int:
        """Total mutations applied"""
        return len(self.mutation_ids)

    def can_undo(self) -> bool:
        """Can undo if cursor > 0"""
        return self.mutation_cursor > 0

    def can_redo(self) -> bool:
        """Can redo if cursor < len(mutations)"""
        return self.mutation_cursor < len(self.mutation_ids)

    def get_dirty_entry_count(self) -> int:
        """Total unique entries with dirty regions"""
        all_dirty_entries = set()
        for region in self.dirty_regions:
            all_dirty_entries.update(region.affected_entry_ids)
        return len(all_dirty_entries)

    def get_dirty_region_by_type(
        self, region_type: DirtyRegionType
    ) -> list[DirtyRegion]:
        """Get dirty regions of specific type"""
        return [r for r in self.dirty_regions if r.region_type == region_type]
