"""Tests for debugging and replay infrastructure."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from backend.core.debugging import (
    DeterminismReport,
    FailureKind,
    FailureRecord,
    FailureTaxonomy,
    ReplaySession,
    ReplaySnapshot,
    SnapshotDiff,
    ValidationResult,
)
from backend.models import BoundingBox, Document, Page, UnknownRegion


@pytest.fixture
def sample_document():
    """Create a sample document for testing."""
    return Document(
        document_id="test_doc_123",
        source_path=Path("/test/resume.pdf"),
        parser_version="0.1.0",
        pages=[
            Page(
                page_index=0,
                width=612.0,
                height=792.0,
                blocks=[],
            )
        ],
    )


@pytest.fixture
def temp_storage(tmp_path):
    """Create temporary storage directory."""
    return tmp_path / "artifacts"


class TestFailureTaxonomy:
    """Tests for failure classification system."""

    def test_classify_unknown_region_column_inversion(self):
        """Test classification of column inversion failure."""
        unknown_region = UnknownRegion(
            page_index=0,
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
            reason="Reading order inversion: columns skipped due to y-gap less than tolerance",
            block_ids=["block_1"],
        )

        kind = FailureTaxonomy.classify_unknown_region(unknown_region)
        assert kind == FailureKind.COLUMN_INVERSION

    def test_classify_unknown_region_orphan_heading(self):
        """Test classification of orphan heading failure."""
        unknown_region = UnknownRegion(
            page_index=0,
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
            reason="orphan heading: candidate heading not linked to any region",
            block_ids=["block_1"],
        )

        kind = FailureTaxonomy.classify_unknown_region(unknown_region)
        assert kind == FailureKind.ORPHAN_HEADING

    def test_classify_unknown_region_fragmented(self):
        """Test classification of fragmented paragraph."""
        unknown_region = UnknownRegion(
            page_index=0,
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
            reason="fragmented paragraph: split across blocks with low continuity",
            block_ids=["block_1", "block_2"],
        )

        kind = FailureTaxonomy.classify_unknown_region(unknown_region)
        assert kind == FailureKind.FRAGMENTED_PARAGRAPH

    def test_create_failure_record(self):
        """Test creating a failure record with evidence."""
        record = FailureTaxonomy.create_failure_record(
            kind=FailureKind.COLUMN_INVERSION,
            page_index=0,
            bbox_x0=10,
            bbox_y0=20,
            bbox_x1=100,
            bbox_y1=120,
            evidence={"y_gap": 5, "x_gap": 150, "threshold": 10},
            region_id="region_123",
        )

        assert record.kind == FailureKind.COLUMN_INVERSION
        assert record.page_index == 0
        assert record.region_id == "region_123"
        assert record.evidence["y_gap"] == 5
        assert len(record.remediation) > 0  # Check that remediation suggestion exists

    def test_analyze_document_failures(self, sample_document):
        """Test analyzing failures in a document."""
        sample_document.unknown_regions = [
            UnknownRegion(
                page_index=0,
                bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
                reason="column inversion detected",
                block_ids=["block_1"],
            ),
            UnknownRegion(
                page_index=0,
                bbox=BoundingBox(x0=100, y0=100, x1=200, y1=200),
                reason="orphan heading found",
                block_ids=["block_2"],
            ),
        ]

        failures = FailureTaxonomy.analyze_document_failures(sample_document)

        assert len(failures) == 2
        assert failures[0].kind == FailureKind.COLUMN_INVERSION
        assert failures[1].kind == FailureKind.ORPHAN_HEADING


class TestReplaySession:
    """Tests for replay system."""

    def test_replay_session_creation(self, sample_document, temp_storage):
        """Test creating a replay session."""
        session = ReplaySession(
            document_id=sample_document.document_id,
            storage_root=temp_storage,
        )

        assert session.document_id == sample_document.document_id
        assert session.storage_root == temp_storage
        assert len(session.stages) == 0

    def test_replay_snapshot_creation(self, sample_document):
        """Test creating a replay snapshot."""
        snapshot = ReplaySnapshot(
            stage_name="extraction",
            document=sample_document,
            artifact_path=None,
            timestamp_created=0.0,
        )

        assert snapshot.stage_name == "extraction"
        assert snapshot.document == sample_document


class TestSnapshotDiff:
    """Tests for snapshot diff generation."""

    def test_diff_identical_documents(self, sample_document):
        """Test diff of identical documents."""
        diff = SnapshotDiff.compute(sample_document, sample_document)

        assert len(diff.added_regions) == 0
        assert len(diff.removed_regions) == 0
        assert len(diff.modified_regions) == 0

    def test_diff_with_added_region(self, sample_document):
        """Test diff detecting added regions."""
        from backend.models import Region

        doc1 = sample_document.model_copy()
        doc2 = sample_document.model_copy()

        region = Region(
            page_index=0,
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
            block_ids=["block_1"],
            confidence=0.9,
        )

        doc2.regions = [region]

        diff = SnapshotDiff.compute(doc1, doc2)

        assert len(diff.added_regions) == 1
        assert len(diff.removed_regions) == 0


class TestDeterminismReport:
    """Tests for determinism validation."""

    def test_determinism_report_identical_outputs(self):
        """Test determinism report with identical outputs."""
        from backend.utils.json import dumps

        # Create documents with identical data (same ID)
        base_doc = Document(document_id="doc1", source_path=Path("/test.pdf"))
        docs = [
            base_doc.model_copy(deep=True),
            base_doc.model_copy(deep=True),
            base_doc.model_copy(deep=True),
        ]

        report = DeterminismReport.validate("test_stage", docs)

        assert report.stage_name == "test_stage"
        assert report.run_count == 3
        assert report.is_deterministic is True
        assert len(set(report.hashes)) == 1

    def test_determinism_report_different_outputs(self):
        """Test determinism report with different outputs."""
        from backend.models import Region, BoundingBox

        doc1 = Document(document_id="doc1", source_path=Path("/test.pdf"))
        doc2 = Document(document_id="doc1", source_path=Path("/test.pdf"))

        # Add region to doc2 to make it different
        region = Region(
            page_index=0,
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=100),
            block_ids=["block_1"],
        )
        doc2.regions = [region]

        report = DeterminismReport.validate("test_stage", [doc1, doc2, doc1])

        assert report.is_deterministic is False
        assert report.error_message is not None


class TestValidationResult:
    """Tests for validation results."""

    def test_validation_result_passed(self):
        """Test validation result for passed test."""
        result = ValidationResult(
            test_name="test_determinism",
            passed=True,
            message="Test passed",
        )

        assert result.passed is True
        assert "test_determinism" in result.test_name

    def test_validation_result_failed(self):
        """Test validation result for failed test."""
        result = ValidationResult(
            test_name="test_determinism",
            passed=False,
            message="Outputs not deterministic",
            details={"reason": "hash mismatch"},
        )

        assert result.passed is False
        assert "hash mismatch" in result.details["reason"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
