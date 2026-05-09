"""Debugging and traceability infrastructure.

Provides:
- Failure taxonomy and classification
- Replay system for re-running pipeline stages
- Deterministic output validation
- Snapshot comparison and diff generation
"""

from backend.core.debugging.base import TraceSink
from backend.core.debugging.replay import (
    DeterminismReport,
    ReplaySession,
    ReplaySnapshot,
    SnapshotDiff,
)
from backend.core.debugging.snapshots import (
    Snapshot,
    SnapshotComparison,
    SnapshotManager,
)
from backend.core.debugging.taxonomy import (
    FailureKind,
    FailureRecord,
    FailureTaxonomy,
)
from backend.core.debugging.validation import (
    DeterministicValidator,
    ValidationResult,
)

__all__ = [
    # Base
    "TraceSink",
    # Replay system
    "ReplaySession",
    "ReplaySnapshot",
    "SnapshotDiff",
    "DeterminismReport",
    # Snapshots
    "Snapshot",
    "SnapshotComparison",
    "SnapshotManager",
    # Taxonomy
    "FailureKind",
    "FailureRecord",
    "FailureTaxonomy",
    # Validation
    "DeterministicValidator",
    "ValidationResult",
]
