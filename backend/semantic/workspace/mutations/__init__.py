"""
Semantic mutations — append-only semantic correction artifacts

Core concept:
- Mutations are immutable after creation
- Mutations are deterministic and replayable
- Mutations preserve provenance
- Mutations are the only way to correct semantic state

Modules:
- base: SemanticMutation base class, MutationType enum
- relabel: RelabelMutation (user-driven label correction)
- split: SplitEntryMutation (divide over-merged entry)
- merge: MergeEntryMutation (combine fragmented entries)
- boundary: BoundaryAdjustmentMutation (correct span ranges)
- ambiguity: ResolveAmbiguityMutation (select from alternatives)
- review: ReviewFlagMutation (mark for human review)
- validation: Mutation schema and constraint validation

Invariants enforced:
- I.7: Human Correction Priority (mutations are primary correction path)
- I.6: Ambiguity Honesty (ambiguity resolution explicit)
- I.8: Provenance Preservation (provenance references maintained)
- I.3: Localized Recomputation (mutations are bounded, local)
"""

from backend.semantic.workspace.mutations.base import (
    MutationType,
    SemanticMutation,
)
from backend.semantic.workspace.mutations.relabel import (
    RelabelMutation,
)
from backend.semantic.workspace.mutations.split import (
    SplitEntryMutation,
)
from backend.semantic.workspace.mutations.merge import (
    MergeEntryMutation,
)
from backend.semantic.workspace.mutations.boundary import (
    BoundaryAdjustmentMutation,
)
from backend.semantic.workspace.mutations.ambiguity import (
    ResolveAmbiguityMutation,
)
from backend.semantic.workspace.mutations.review import (
    ReviewFlagMutation,
)
from backend.semantic.workspace.mutations.validation import (
    MutationValidationError,
    validate_mutation_schema,
    validate_split_mutation,
    validate_merge_mutation,
    validate_boundary_mutation,
    validate_ambiguity_mutation,
    validate_mutation_no_duplicates,
    validate_mutation_complete,
)

__all__ = [
    # Enums
    "MutationType",
    # Base
    "SemanticMutation",
    # Specific mutations
    "RelabelMutation",
    "SplitEntryMutation",
    "MergeEntryMutation",
    "BoundaryAdjustmentMutation",
    "ResolveAmbiguityMutation",
    "ReviewFlagMutation",
    # Validation
    "MutationValidationError",
    "validate_mutation_schema",
    "validate_split_mutation",
    "validate_merge_mutation",
    "validate_boundary_mutation",
    "validate_ambiguity_mutation",
    "validate_mutation_no_duplicates",
    "validate_mutation_complete",
]
