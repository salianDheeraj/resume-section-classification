"""
Workspace enums — immutable state representations
"""

from enum import Enum


class WorkspaceState(str, Enum):
    """State of semantic workspace"""
    EMPTY = "empty"  # No mutations applied
    ACTIVE = "active"  # Mutations applied, no issues
    REQUIRES_REVIEW = "requires_review"  # Contains flagged entries
    REPLAY_MODE = "replay_mode"  # Historical state (readonly view)
    DIVERGED = "diverged"  # State mismatch detected


class MutationState(str, Enum):
    """State of mutation within workspace"""
    PENDING = "pending"  # Queued, not yet applied
    APPLIED = "applied"  # Successfully applied
    ROLLED_BACK = "rolled_back"  # Undone
    CONFLICTED = "conflicted"  # Rejected due to conflict


class ProjectionState(str, Enum):
    """State of workspace projection"""
    FRESH = "fresh"  # Just computed from workspace
    STALE = "stale"  # Workspace modified since projection
    INVALIDATED = "invalidated"  # Dirty regions detected


class ReviewState(str, Enum):
    """Review escalation state"""
    NONE = "none"  # No review needed
    AMBIGUITY = "ambiguity"  # Ambiguous entry
    CONFIDENCE_LOW = "confidence_low"  # Low confidence
    PARSER_UNCERTAIN = "parser_uncertain"  # Parser refused
    USER_FLAGGED = "user_flagged"  # Manually flagged


class DirtyRegionType(str, Enum):
    """Type of region invalidated by mutation"""
    ENTRY = "entry"  # Entry and immediate neighbors
    SECTION = "section"  # Section boundaries
    AMBIGUITY = "ambiguity"  # Ambiguity flags
    CONFIDENCE = "confidence"  # Confidence scores
    CONTAINMENT = "containment"  # Visual grouping


class RecomputeLevel(str, Enum):
    """Scope of localized recomputation"""
    ENTRY_ONLY = "entry_only"  # Single entry
    ENTRY_NEIGHBORS = "entry_neighbors"  # ±2 entries
    SECTION = "section"  # Full section
    SECTION_BOUNDARY = "section_boundary"  # Adjacent sections
    DOCUMENT = "document"  # Full document (rare)


class MutationType(str, Enum):
    """Types of mutations supported"""
    RELABEL_ENTRY = "relabel_entry"
    SPLIT_ENTRY = "split_entry"
    MERGE_ENTRIES = "merge_entries"
    MOVE_ENTRY_TO_SECTION = "move_entry_to_section"
    RESOLVE_AMBIGUITY = "resolve_ambiguity"
    RESTORE_PARSER_PROPOSAL = "restore_parser_proposal"
    FLAG_FOR_REVIEW = "flag_for_review"
    RESOLVE_PARSER_UNCERTAIN = "resolve_parser_uncertain"
