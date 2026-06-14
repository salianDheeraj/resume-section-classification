from importlib import import_module

from .replay_cursor import ReplayCursor
from .replay_snapshot import ReplaySnapshot
from .replay_diff import ReplayDiff
from .replay_engine import ReplayEngine
from .replay_validation import ReplayValidationError, ReplayValidator

__all__ = [
    "ReplayCursor",
    "ReplaySnapshot",
    "ReplayDiff",
    "ReplayEngine",
    "ReplayValidationError",
    "ReplayValidator",
]


def __getattr__(name: str):
    if name in {"ReplayInspector", "ReplayDiffInspector", "ReplayConsistencyInspector"}:
        module = import_module("backend.semantic.replay.replay_inspector")
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
