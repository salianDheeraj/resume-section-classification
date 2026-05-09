"""Snapshot and comparison utilities for debugging.

Enables comparing document states across pipeline stages to detect regressions
and validate that outputs are stable.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from backend.utils.json import dumps, write_json


@dataclass(slots=True)
class Snapshot:
    """Immutable snapshot of a document at a point in time."""

    label: str
    """Human-readable label (e.g., 'before_grouping', 'after_ordering')."""

    document: Document
    hash_digest: str = ""
    """SHA256 hash of serialized document."""

    timestamp_unix: float = 0.0
    """Unix timestamp when snapshot was created."""

    metadata: dict[str, Any] = field(default_factory=dict)
    """Additional metadata for debugging context."""

    def compute_hash(self) -> str:
        """Compute SHA256 hash of this snapshot's document.

        Returns:
            Hex digest of SHA256.
        """
        serialized = dumps(self.document.model_dump(mode="json"))
        return hashlib.sha256(serialized.encode()).hexdigest()


@dataclass(slots=True)
class SnapshotComparison:
    """Comparison result between two snapshots."""

    snapshot_a_label: str
    snapshot_b_label: str
    hash_a: str
    hash_b: str
    is_identical: bool
    """True if both snapshots have identical documents."""

    regions_added: int = 0
    regions_removed: int = 0
    regions_modified: int = 0

    unknown_regions_added: int = 0
    unknown_regions_removed: int = 0

    reading_order_nodes_added: int = 0
    reading_order_nodes_removed: int = 0

    traces_added: int = 0

    changes_detail: dict[str, Any] = field(default_factory=dict)
    """Structured details of changes."""


class SnapshotManager:
    """Manage document snapshots and comparisons."""

    def __init__(self, storage_root: Path):
        """Initialize snapshot manager.

        Args:
            storage_root: Root directory for artifact storage.
        """
        self.storage_root = storage_root
        self.layout = StorageLayout(root=storage_root)
        self.artifacts = ArtifactStore(layout=self.layout)

    def create_snapshot(
        self,
        document: Document,
        label: str,
        metadata: dict[str, Any] | None = None,
    ) -> Snapshot:
        """Create a snapshot of a document.

        Args:
            document: Document to snapshot.
            label: Human-readable label.
            metadata: Optional metadata dictionary.

        Returns:
            Snapshot object.
        """
        import time

        snapshot = Snapshot(
            label=label,
            document=document,
            timestamp_unix=time.time(),
            metadata=metadata or {},
        )

        snapshot.hash_digest = snapshot.compute_hash()

        return snapshot

    def save_snapshot(
        self,
        snapshot: Snapshot,
        run_id: str,
    ) -> Path:
        """Save snapshot to storage.

        Args:
            snapshot: Snapshot to save.
            run_id: Run identifier for organizing snapshots.

        Returns:
            Path where snapshot was saved.
        """
        self.artifacts.ensure()

        # Use label and run_id for filename
        filename = f"snapshot_{run_id}_{snapshot.label}"

        return self.artifacts.save_model("normalized", filename, snapshot.model_dump())

    def load_snapshot(self, snapshot_path: Path) -> Snapshot:
        """Load a snapshot from storage.

        Args:
            snapshot_path: Path to snapshot file.

        Returns:
            Loaded Snapshot object.

        Raises:
            FileNotFoundError: If snapshot file doesn't exist.
        """
        import json

        if not snapshot_path.exists():
            raise FileNotFoundError(f"Snapshot not found: {snapshot_path}")

        content = snapshot_path.read_text(encoding="utf-8")
        data = json.loads(content)

        return Snapshot(
            label=data.get("label", "unknown"),
            document=Document.model_validate(data.get("document", {})),
            hash_digest=data.get("hash_digest", ""),
            timestamp_unix=data.get("timestamp_unix", 0.0),
            metadata=data.get("metadata", {}),
        )

    def compare_snapshots(
        self,
        snapshot_a: Snapshot,
        snapshot_b: Snapshot,
    ) -> SnapshotComparison:
        """Compare two snapshots and generate a detailed diff.

        Args:
            snapshot_a: First snapshot (baseline).
            snapshot_b: Second snapshot (comparison).

        Returns:
            SnapshotComparison with differences.
        """
        comparison = SnapshotComparison(
            snapshot_a_label=snapshot_a.label,
            snapshot_b_label=snapshot_b.label,
            hash_a=snapshot_a.hash_digest,
            hash_b=snapshot_b.hash_digest,
            is_identical=snapshot_a.hash_digest == snapshot_b.hash_digest,
        )

        if comparison.is_identical:
            return comparison

        # Detailed comparison
        doc_a = snapshot_a.document
        doc_b = snapshot_b.document

        # Regions
        regions_a = {r.region_id: r for r in doc_a.regions}
        regions_b = {r.region_id: r for r in doc_b.regions}

        for rid in regions_b:
            if rid not in regions_a:
                comparison.regions_added += 1

        for rid in regions_a:
            if rid not in regions_b:
                comparison.regions_removed += 1
            elif regions_a[rid] != regions_b[rid]:
                comparison.regions_modified += 1

        # Unknown regions
        unknown_a = {r.unknown_region_id: r for r in doc_a.unknown_regions}
        unknown_b = {r.unknown_region_id: r for r in doc_b.unknown_regions}

        for uid in unknown_b:
            if uid not in unknown_a:
                comparison.unknown_regions_added += 1

        for uid in unknown_a:
            if uid not in unknown_b:
                comparison.unknown_regions_removed += 1

        # Reading order nodes
        nodes_a = {n.node_id: n for n in doc_a.reading_order_nodes}
        nodes_b = {n.node_id: n for n in doc_b.reading_order_nodes}

        for nid in nodes_b:
            if nid not in nodes_a:
                comparison.reading_order_nodes_added += 1

        for nid in nodes_a:
            if nid not in nodes_b:
                comparison.reading_order_nodes_removed += 1

        # Traces
        traces_a = {t.trace_id: t for t in doc_a.traces}
        traces_b = {t.trace_id: t for t in doc_b.traces}

        for tid in traces_b:
            if tid not in traces_a:
                comparison.traces_added += 1

        # Build changes detail
        comparison.changes_detail = {
            "regions": {
                "added": comparison.regions_added,
                "removed": comparison.regions_removed,
                "modified": comparison.regions_modified,
            },
            "unknown_regions": {
                "added": comparison.unknown_regions_added,
                "removed": comparison.unknown_regions_removed,
            },
            "reading_order_nodes": {
                "added": comparison.reading_order_nodes_added,
                "removed": comparison.reading_order_nodes_removed,
            },
            "traces_added": comparison.traces_added,
        }

        return comparison

    def model_dump(self) -> dict[str, Any]:
        """Export to dictionary for JSON serialization."""
        return {
            "label": self.label,
            "document": self.document.model_dump(mode="json"),
            "hash_digest": self.hash_digest,
            "timestamp_unix": self.timestamp_unix,
            "metadata": self.metadata,
        }


__all__ = [
    "Snapshot",
    "SnapshotComparison",
    "SnapshotManager",
]
