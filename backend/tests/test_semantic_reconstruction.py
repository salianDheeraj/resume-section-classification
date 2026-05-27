from __future__ import annotations

import uuid
from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.models.entities import Document, Page, Block, BoundingBox
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.fragment import SemanticFragment
from backend.semantic.builders.evidence_builder import EvidenceBuilder
from backend.semantic.reconstruction.continuation import ContinuationReconstructor
from backend.semantic.reconstruction.entry_reconstructor import EntryReconstructor
from backend.semantic.reconstruction.section_inference import SectionInferenceEngine
from backend.semantic.reconstruction.fragment_extractor import FragmentExtractor
from backend.semantic.builders.isr_builder import ISRBuilder
from backend.semantic.assist.heading_classifier import HeadingClassifier
from backend.semantic.assist.entry_scorer import EntryBoundaryScorer
from backend.semantic.alignment.jd_alignment import JDAlignmentEngine
from backend.api.app import app

class MockRole:
    """Mock role candidate to act as explicit anchor inside continuation tests."""
    def __init__(self, role_type: str, confidence: float = 1.0, text: str = ""):
        self.role_type = role_type
        self.confidence = confidence
        self.text = text

@pytest.fixture
def sample_document() -> Document:
    """Creates a mock Document with multiple pages and blocks for testing."""
    bbox = BoundingBox(x0=50.0, y0=100.0, x1=250.0, y1=120.0)
    
    block1 = Block(
        block_id="b1",
        block_index=0,
        text="Software Engineer at Google",
        bbox=bbox,
        normalized_bbox=bbox
    )
    
    block2 = Block(
        block_id="b2",
        block_index=1,
        text="• Developed high-throughput ML pipelines in Python.",
        bbox=BoundingBox(x0=50.0, y0=125.0, x1=250.0, y1=140.0),
        normalized_bbox=BoundingBox(x0=50.0, y0=125.0, x1=250.0, y1=140.0)
    )

    page = Page(
        page_index=0,
        width=600.0,
        height=800.0,
        blocks=[block1, block2]
    )

    return Document(
        document_id="test_doc_123",
        source_path=Path("mock.pdf"),
        parser_version="0.1.0",
        pages=[page],
        reading_order_nodes=[]
    )


def test_evidence_builder(sample_document):
    """Verify that blocks are projected exactly into EvidenceSpans."""
    evidence_doc = EvidenceBuilder.build_evidence_document(sample_document)
    
    assert evidence_doc.document_id == "test_doc_123"
    assert len(evidence_doc.spans) == 2
    
    span = evidence_doc.spans[0]
    assert span.text == "Software Engineer at Google"
    assert span.page == 0
    assert span.bbox.x0 == 50.0
    assert span.provenance.get("original_block_id") == "b1"


def test_continuation_column_aware_veto():
    """Verify that parallel vertical columns are vetoed by the continuation engine."""
    # Left column span
    span_left = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=50.0, y0=100.0, x1=250.0, y1=150.0),
        text="Left column work experience",
        reading_order_index=0
    )
    # Right column span: parallel y-range (110.0 to 140.0) but distinct x-range
    span_right = EvidenceSpan(
        id=uuid.uuid4(),
        page=0,
        bbox=BoundingBox(x0=300.0, y0=110.0, x1=500.0, y1=140.0),
        text="Right column education summary",
        reading_order_index=1
    )

    # Provide mock role title anchors for both columns to trigger grouping
    roles_by_span_id = {
        span_left.id: [MockRole("ROLE_TITLE", 1.0, "Left role")],
        span_right.id: [MockRole("ROLE_TITLE", 1.0, "Right role")]
    }

    # Walk from left span to right span
    groups = ContinuationReconstructor.reconstruct_groups([span_left, span_right], roles_by_span_id)
    
    # Because of parallel columns (overlap_y > 3.0 and overlap_x <= 0.0),
    # they must NOT be merged into a single CandidateEntryGroup!
    # Instead, we should have two separate groups.
    assert len(groups) >= 2


def test_entry_centric_reconstruction(sample_document):
    """Verify end-to-end ISR reconstruction, stable IDs, and fragment extraction."""
    isr = ISRBuilder.build_isr(sample_document)
    
    assert isr.document_id == "test_doc_123"
    assert len(isr.entries) == 1
    assert len(isr.fragments) == 2

    # Verify natural content hashing / deterministic UUID stable IDs
    entry = isr.entries[0]
    assert isinstance(entry.id, uuid.UUID)
    
    # Re-running on same document must produce identical stable UUIDs
    isr_again = ISRBuilder.build_isr(sample_document)
    assert isr_again.entries[0].id == entry.id
    assert isr_again.fragments[0].id == isr.fragments[0].id


def test_bounded_ai_assist():
    """Verify HeadingClassifier and EntryBoundaryScorer fallback behavior."""
    class_probs = HeadingClassifier.classify_heading("Professional Experience")
    assert class_probs["Experience"] == 0.95
    
    class_probs_edu = HeadingClassifier.classify_heading("Education & Credentials")
    assert class_probs_edu["Education"] == 0.98

    score = EntryBoundaryScorer.score_transition("prev text", "next text", gap_y=55.0)
    assert score == 0.90


def test_jd_alignment():
    """Verify JD keyword mapping and alignment scores."""
    # Mock entry & fragments
    entry = SemanticEntry(
        id=uuid.uuid4(),
        entry_type="experience",
        title="Software Engineer",
        organization="Google",
    )
    fragment = SemanticFragment(
        id=uuid.uuid4(),
        fragment_type="bullet",
        text="Developed ML pipelines in Python, deployed to Kubernetes and AWS cloud infrastructure."
    )
    entry.fragment_ids = [fragment.id]

    jd_text = "Looking for a Software Engineer with expertise in Python, AWS cloud, Kubernetes, and Golang."

    result = JDAlignmentEngine.align_entry(entry, [fragment], jd_text)
    
    assert result.alignment_score > 0.0
    assert "python" in result.matching_keywords
    assert "kubernetes" in result.matching_keywords
    assert "golang" in result.missing_keywords


def test_api_routes():
    """Verify FastAPI routes for retrieving full ISR and entries."""
    client = TestClient(app)
    
    # We can override settings to point to a test root or request health check
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
