"""
Entry-level structural assembly module.

Provides bounded local reconstruction of hierarchical entry structure:
- Role candidate detection
- Entry boundary detection
- Semantic entry assembly
- Continuation stabilization
"""

from backend.core.entries.models import (
    ContinuationAnalysis,
    CohesionSignals,
    EntryBoundaryCandidate,
    EntryType,
    OwnershipCandidate,
    RoleCandidate,
    RoleType,
    SemanticEntryCandidate,
    BlockContinuationTrace,
    EntryExtensionTrace,
    BulletGroup,
    ParagraphGroup,
    EntryInterior,
    BulletGroupTrace,
    InteriorTrace,
)
from backend.core.entries.roles import (
    assemble_role_candidates,
    detect_bullet,
    detect_date_range,
    detect_organization,
    detect_role_title,
    detect_section_heading,
)
from backend.core.entries.assembly import (
    EntryAssemblyEngine,
    VetoSignal,
    check_veto_rules,
    calculate_continuation_penalty,
)
from backend.core.entries.pipeline import EntryPipeline

__all__ = [
    # Models
    "RoleCandidate",
    "RoleType",
    "EntryBoundaryCandidate",
    "EntryType",
    "SemanticEntryCandidate",
    "OwnershipCandidate",
    "ContinuationAnalysis",
    "CohesionSignals",
    "BlockContinuationTrace",
    "EntryExtensionTrace",
    "BulletGroup",
    "ParagraphGroup",
    "EntryInterior",
    "BulletGroupTrace",
    "InteriorTrace",
    # Detectors
    "detect_organization",
    "detect_role_title",
    "detect_date_range",
    "detect_bullet",
    "detect_section_heading",
    "assemble_role_candidates",
    # Assembly
    "EntryAssemblyEngine",
    "VetoSignal",
    "check_veto_rules",
    "calculate_continuation_penalty",
    # Pipeline
    "EntryPipeline",
]
