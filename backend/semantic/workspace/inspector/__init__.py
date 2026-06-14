"""
Entry-centric inspection layer for bounded semantic correction.

Purpose:
- Inspect entry state and mutation history
- Analyze ambiguity and confidence
- Replay and timeline analysis
- Enable human review and debugging

Public API:
- EntryInspectionContext: Main inspection context
- EntryInspector: Entry-centric inspection
- AmbiguityInspector: Ambiguity analysis
- ConfidenceInspector: Confidence breakdown
- ReplayInspector: Timeline and replay
"""

# Models
from backend.semantic.workspace.inspector.inspector_models import (
    AmbiguityAnalysis,
    AmbiguityReason,
    ConfidenceBreakdown,
    ConfidenceComponent,
    EntryInspectionContext,
    EntryState,
    MutationRecord,
    MutationType,
)

# Inspectors
from backend.semantic.workspace.inspector.ambiguity_inspector import (
    AmbiguityInspectionError,
    AmbiguityInspector,
)
from backend.semantic.workspace.inspector.confidence_inspector import (
    ConfidenceInspectionError,
    ConfidenceInspector,
)
from backend.semantic.workspace.inspector.entry_inspector import (
    EntryInspectionError,
    EntryInspector,
)
from backend.semantic.workspace.inspector.replay_inspector import (
    ReplayInspectionError,
    ReplayInspector,
)

__all__ = [
    # Models
    "AmbiguityAnalysis",
    "AmbiguityReason",
    "ConfidenceBreakdown",
    "ConfidenceComponent",
    "EntryInspectionContext",
    "EntryState",
    "MutationRecord",
    "MutationType",
    # Inspectors
    "AmbiguityInspectionError",
    "AmbiguityInspector",
    "ConfidenceInspectionError",
    "ConfidenceInspector",
    "EntryInspectionError",
    "EntryInspector",
    "ReplayInspectionError",
    "ReplayInspector",
]
