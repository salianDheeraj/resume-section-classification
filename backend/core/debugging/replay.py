"""Replay system for re-running pipeline stages from intermediate artifacts."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.core.config import get_settings
from backend.core.fragmentation.pipeline import FragmentationStage
from backend.core.headings.pipeline import HeadingDetectionStage
from backend.core.grouping.pipeline import RegionGroupingStage
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.core.pipeline import PipelineContext, PipelineStage
from backend.core.reading_graph.pipeline import ReadingGraphStage
from backend.core.sections.pipeline import SectionReconstructionStage
from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from backend.utils.json import dumps


@dataclass(slots=True)
class ReplaySnapshot:
    """Immutable snapshot of document state at a pipeline stage."""

    stage_name: str
    document: Document
    artifact_path: Path | None = None
    timestamp_created: float = 0.0


@dataclass(slots=True)
class ReplaySession:
    """Session for replaying and inspecting pipeline stages.

    Enables:
    - Loading intermediate artifacts
    - Re-running stages
    - Comparing before/after states
    - Validating determinism
    """

    document_id: str
    storage_root: Path
    stages: dict[str, ReplaySnapshot] = field(default_factory=dict)
    """Snapshots by stage name: extraction, normalization, fragmentation, ordering, grouping, headings, sections, overlays."""

    @property
    def storage_layout(self) -> StorageLayout:
        """Get storage layout for this session."""
        return StorageLayout(root=self.storage_root)

    @property
    def artifacts(self) -> ArtifactStore:
        """Get artifact store for this session."""
        return ArtifactStore(layout=self.storage_layout)

    async def load_artifact(self, stage: str, artifact_name: str) -> Document:
        """Load a document from an intermediate artifact.

        Args:
            stage: Stage name (raw, normalized, ordering, grouping).
            artifact_name: Artifact filename without path.

        Returns:
            Loaded Document model.

        Raises:
            FileNotFoundError: If artifact does not exist.
        """
        kind_mapping = {
            "raw": "raw",
            "normalized": "normalized",
            "fragmentation": "normalized",
            "ordering": "normalized",
            "grouping": "normalized",
            "headings": "normalized",
            "sections": "normalized",
            "overlays": "overlays",
        }
        kind = kind_mapping.get(stage, "normalized")

        artifact_dir = self.storage_layout.resolve(kind)  # type: ignore
        artifact_path = artifact_dir / artifact_name

        if not artifact_path.exists():
            candidates = sorted(artifact_dir.glob(f"*{artifact_name}"))
            if not candidates:
                candidates = sorted(artifact_dir.glob(f"*{artifact_name.replace('.json', '')}*.json"))
            if not candidates:
                raise FileNotFoundError(f"Artifact not found: {artifact_path}")
            artifact_path = candidates[-1]

        content = artifact_path.read_text(encoding="utf-8")
        data = json.loads(content)

        return Document.model_validate(data)

    async def replay_stage(
        self,
        stage_name: str,
        previous_document: Document,
        context: PipelineContext,
    ) -> Document:
        """Re-run a pipeline stage from its previous output.

        Args:
            stage_name: Name of stage (extraction, normalization, ordering, grouping, headings).
            previous_document: Document from previous stage.
            context: Pipeline context with run_id, parser_version, storage_root.

        Returns:
            Document after stage execution.
        """
        # Import ownership stage lazily to avoid circular import with overlays
        from backend.core.ownership.pipeline import OwnershipPropagationStage
        from backend.core.overlays.pipeline import OverlayGenerationStage

        stages: dict[str, PipelineStage] = {
            "normalization": GeometryNormalizationStage(),
            "fragmentation": FragmentationStage(),
            "ordering": ReadingGraphStage(),
            "grouping": RegionGroupingStage(),
            "headings": HeadingDetectionStage(),
            "ownership": OwnershipPropagationStage(),
            "sections": SectionReconstructionStage(),
            "overlays": OverlayGenerationStage(),
        }

        if stage_name not in stages:
            raise ValueError(
                f"Unknown stage: {stage_name}. "
                f"Available: {list(stages.keys())}"
            )

        stage = stages[stage_name]
        result = await stage.run(previous_document, context)

        # Store snapshot
        self.stages[stage_name] = ReplaySnapshot(
            stage_name=stage_name,
            document=result,
            artifact_path=None,
        )

        return result

    def snapshot_diff(
        self,
        before: Document,
        after: Document,
    ) -> SnapshotDiff:
        """Compute differences between two document states.

        Detects:
        - Regions added/removed/modified
        - Unknown regions added/removed
        - Reading order changes
        - Trace additions
        - Confidence shifts

        Args:
            before: Document state before stage.
            after: Document state after stage.

        Returns:
            SnapshotDiff with structured changes.
        """
        return SnapshotDiff.compute(before, after)

    async def validate_determinism(
        self,
        stage_name: str,
        previous_document: Document,
        context: PipelineContext,
        runs: int = 3,
    ) -> DeterminismReport:
        """Validate that a stage produces deterministic output.

        Re-runs the stage N times and verifies outputs are identical.

        Args:
            stage_name: Stage to validate.
            previous_document: Input document.
            context: Pipeline context.
            runs: Number of runs to perform.

        Returns:
            DeterminismReport with results.
        """
        outputs = []

        for i in range(runs):
            result = await self.replay_stage(stage_name, previous_document, context)
            outputs.append(result)

        return DeterminismReport.validate(stage_name, outputs)


@dataclass(slots=True)
class SnapshotDiff:
    """Structured diff between two document snapshots."""

    added_regions: list[Any] = field(default_factory=list)
    removed_regions: list[Any] = field(default_factory=list)
    modified_regions: list[dict[str, Any]] = field(default_factory=list)
    """List of {region_id, changes: {field: [before, after]}}."""

    added_unknown_regions: list[Any] = field(default_factory=list)
    removed_unknown_regions: list[Any] = field(default_factory=list)

    added_trace_ids: list[str] = field(default_factory=list)
    confidence_shifts: list[dict[str, Any]] = field(default_factory=list)
    """List of {region_id, old_confidence, new_confidence}."""

    @staticmethod
    def compute(before: Document, after: Document) -> SnapshotDiff:
        """Compute diff between two documents."""
        diff = SnapshotDiff()

        # Regions: compare by region_id
        before_regions = {r.region_id: r for r in before.regions}
        after_regions = {r.region_id: r for r in after.regions}

        for region_id, after_region in after_regions.items():
            if region_id not in before_regions:
                diff.added_regions.append(after_region)
            else:
                before_region = before_regions[region_id]
                changes = {}

                if before_region.confidence != after_region.confidence:
                    changes["confidence"] = [
                        before_region.confidence,
                        after_region.confidence,
                    ]

                if before_region.block_ids != after_region.block_ids:
                    changes["block_ids"] = [
                        before_region.block_ids,
                        after_region.block_ids,
                    ]

                if changes:
                    diff.modified_regions.append(
                        {
                            "region_id": region_id,
                            "changes": changes,
                        }
                    )
                    diff.confidence_shifts.append(
                        {
                            "region_id": region_id,
                            "old_confidence": before_region.confidence,
                            "new_confidence": after_region.confidence,
                        }
                    )

        for region_id in before_regions:
            if region_id not in after_regions:
                diff.removed_regions.append(before_regions[region_id])

        # Unknown regions
        before_unknown = {r.unknown_region_id: r for r in before.unknown_regions}
        after_unknown = {r.unknown_region_id: r for r in after.unknown_regions}

        for unknown_id in after_unknown:
            if unknown_id not in before_unknown:
                diff.added_unknown_regions.append(after_unknown[unknown_id])

        for unknown_id in before_unknown:
            if unknown_id not in after_unknown:
                diff.removed_unknown_regions.append(before_unknown[unknown_id])

        # Traces
        before_trace_ids = {t.trace_id for t in before.traces}
        after_trace_ids = {t.trace_id for t in after.traces}
        diff.added_trace_ids = sorted(list(after_trace_ids - before_trace_ids))

        return diff


@dataclass(slots=True)
class DeterminismReport:
    """Report on determinism validation results."""

    stage_name: str
    run_count: int
    is_deterministic: bool
    """All runs produced identical outputs."""

    hashes: list[str] = field(default_factory=list)
    """SHA256 hashes of each run's output."""

    error_message: str | None = None

    @staticmethod
    def validate(stage_name: str, outputs: list[Document]) -> DeterminismReport:
        """Validate that all outputs are identical.

        Args:
            stage_name: Name of stage being validated.
            outputs: List of Document outputs from multiple runs.

        Returns:
            DeterminismReport with results.
        """
        import hashlib

        if not outputs:
            return DeterminismReport(
                stage_name=stage_name,
                run_count=0,
                is_deterministic=False,
                error_message="No outputs to validate",
            )

        hashes = []
        for output in outputs:
            # Serialize deterministically
            serialized = dumps(output.model_dump(mode="json"))
            hash_val = hashlib.sha256(serialized.encode()).hexdigest()
            hashes.append(hash_val)

        is_deterministic = len(set(hashes)) == 1

        report = DeterminismReport(
            stage_name=stage_name,
            run_count=len(outputs),
            is_deterministic=is_deterministic,
            hashes=hashes,
        )

        if not is_deterministic:
            report.error_message = (
                f"Output not deterministic: {len(set(hashes))} distinct hashes "
                f"across {len(outputs)} runs"
            )

        return report
