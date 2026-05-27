"""
Tests for local structural coherence interior reconstruction.
"""

from __future__ import annotations

import pytest

from backend.core.entries.models import (
    RoleCandidate,
    RoleType,
    SemanticEntryCandidate,
)
from backend.core.entries.interior import (
    classify_block,
    group_bullets,
    group_paragraphs,
    assemble_entry_interior,
    score_entry_coherence,
)
from backend.core.entries.pipeline import EntryPipeline
from backend.models.entities import BoundingBox, Block, Line, Span


@pytest.fixture
def create_block():
    """Helper fixture to create blocks with spans and text."""
    def _create(index: int, text: str, x0: float, y0: float, x1: float, y1: float, font_size: float = 10.0):
        span = Span(text=text, bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1), font_size=font_size)
        line = Line(line_index=0, text=text, bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1), spans=[span])
        return Block(block_index=index, block_id=f"block_{index}", text=text, bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1), lines=[line])
    return _create


class TestBlockClassification:
    """Verify block classification mapping."""
    
    def test_classify_metadata(self, create_block):
        block = create_block(0, "Senior Software Engineer", 72.0, 100.0, 200.0, 115.0)
        role = RoleCandidate(role_type=RoleType.ROLE_TITLE, text="Senior Software Engineer", block_id="block_0", confidence=0.9, typography_score=0.9, lexical_score=0.9, contextual_score=0.9)
        assert classify_block(block, [role]) == "metadata"
        
    def test_classify_bullet(self, create_block):
        block = create_block(1, "• Delivered robust parser", 72.0, 120.0, 300.0, 135.0)
        assert classify_block(block, []) == "bullet"
        
    def test_classify_paragraph(self, create_block):
        block = create_block(2, "Responsible for leading a cross-functional team of 10 engineers to deliver complex systems.", 72.0, 140.0, 450.0, 175.0)
        assert classify_block(block, []) == "paragraph"
        
    def test_classify_fragment(self, create_block):
        block = create_block(3, "Java, Python", 72.0, 180.0, 150.0, 195.0)
        assert classify_block(block, []) == "fragment"


class TestBulletGrouping:
    """Verify bullet list sequence grouping heuristics."""
    
    def test_contiguous_bullet_grouping(self, create_block):
        blocks = [
            create_block(0, "• First bullet point", 72.0, 100.0, 200.0, 115.0),
            create_block(1, "• Second bullet point", 72.0, 120.0, 200.0, 135.0),
            create_block(2, "• Third bullet point", 72.0, 140.0, 200.0, 155.0),
        ]
        classifications = {0: "bullet", 1: "bullet", 2: "bullet"}
        groups, traces = group_bullets("test_entry", blocks, [0, 1, 2], classifications, {})
        
        assert len(groups) == 1
        assert groups[0].block_count == 3
        assert groups[0].block_indices == [0, 1, 2]
        assert groups[0].bullet_type == "marker"
        
    def test_hanging_description_continuation(self, create_block):
        blocks = [
            create_block(0, "• Bullet starting a list", 72.0, 100.0, 200.0, 115.0),
            create_block(1, "this text continues the bullet", 85.0, 118.0, 200.0, 130.0), # aligned right (indent=85), y-gap=3.0
            create_block(2, "• Next separate bullet", 72.0, 135.0, 200.0, 150.0),
        ]
        classifications = {0: "bullet", 1: "paragraph", 2: "bullet"}
        groups, traces = group_bullets("test_entry", blocks, [0, 1, 2], classifications, {})
        
        assert len(groups) == 1
        # The hanging description is successfully absorbed into the first bullet group!
        assert groups[0].block_indices == [0, 1, 2]
        
    def test_gap_and_indentation_breaks(self, create_block):
        blocks = [
            create_block(0, "• First bullet point", 72.0, 100.0, 200.0, 115.0),
            create_block(1, "• Separated by large vertical gap", 72.0, 150.0, 200.0, 165.0), # y-gap = 35.0 (> 18.0)
            create_block(2, "• Separated by indentation change", 90.0, 175.0, 200.0, 190.0), # indent delta = 18.0 (> 8.0)
        ]
        classifications = {0: "bullet", 1: "bullet", 2: "bullet"}
        groups, traces = group_bullets("test_entry", blocks, [0, 1, 2], classifications, {})
        
        # Split into three separate bullet groups because of gap and indentation breaks!
        assert len(groups) == 3


class TestParagraphGrouping:
    """Verify residual text blocks grouping."""
    
    def test_contiguous_paragraphs(self, create_block):
        blocks = [
            create_block(0, "Responsible for managing standard databases and cloud data lakes.", 72.0, 100.0, 400.0, 120.0),
            create_block(1, "Helped coordinate multiple teams across standard business operations.", 72.0, 125.0, 400.0, 145.0),
        ]
        classifications = {0: "paragraph", 1: "paragraph"}
        groups = group_paragraphs("test_entry", blocks, [0, 1], classifications, set())
        
        assert len(groups) == 1
        assert groups[0].block_indices == [0, 1]
        assert groups[0].position == "standalone"


class TestInteriorReconstructionAndCoherence:
    """Verify top-level interior assembly and scoring functions."""
    
    def test_assemble_complete_interior(self, create_block):
        blocks = [
            create_block(0, "Google", 72.0, 100.0, 150.0, 115.0, 12.0),
            create_block(1, "Software Engineer", 72.0, 120.0, 200.0, 135.0, 11.0),
            create_block(2, "• Built query engines", 72.0, 145.0, 300.0, 160.0, 10.0),
            create_block(3, "• Designed schema maps", 72.0, 165.0, 300.0, 180.0, 10.0),
            create_block(4, "This paragraph summarizes engineering work details.", 72.0, 195.0, 400.0, 215.0, 10.0),
        ]
        
        # Mock role candidates
        roles = [
            RoleCandidate(role_type=RoleType.ORGANIZATION, text="Google", block_id="block_0", confidence=0.9, typography_score=0.9, lexical_score=0.9, contextual_score=0.9),
            RoleCandidate(role_type=RoleType.ROLE_TITLE, text="Software Engineer", block_id="block_1", confidence=0.9, typography_score=0.9, lexical_score=0.9, contextual_score=0.9),
            RoleCandidate(role_type=RoleType.BULLET, text="• Built query engines", block_id="block_2", confidence=0.9, typography_score=0.0, lexical_score=0.0, contextual_score=0.0),
            RoleCandidate(role_type=RoleType.BULLET, text="• Designed schema maps", block_id="block_3", confidence=0.9, typography_score=0.0, lexical_score=0.0, contextual_score=0.0),
        ]
        
        roles_by_block = {0: [roles[0]], 1: [roles[1]], 2: [roles[2]], 3: [roles[3]]}
        
        entry = SemanticEntryCandidate(
            entry_id="test_entry",
            section_id="sec_0",
            start_block_index=0,
            end_block_index=4,
            organization_roles=[roles[0]],
            role_title_roles=[roles[1]],
            bullet_roles=[roles[2], roles[3]],
            block_ownership={"block_0": 0.9, "block_1": 0.9, "block_2": 0.9, "block_3": 0.9, "block_4": 0.8},
            overall_confidence=0.88,
            boundary_confidence=0.9,
            coherence_score=0.0,
        )
        
        interior = assemble_entry_interior(entry, blocks, roles_by_block)
        
        assert interior.has_metadata is True
        assert interior.has_bullets is True
        assert interior.has_paragraphs is True
        assert len(interior.bullet_groups) == 1
        assert len(interior.paragraph_groups) == 1
        
        # Coherence scores populated
        assert entry.coherence_score > 0.6
        assert "indentation_consistency" in entry.coherence_signals
        assert "typography_consistency" in entry.coherence_signals


class TestPipelineIntegration:
    """Verify that running EntryPipeline successfully outputs structural interior."""
    
    def test_pipeline_reconstructs_interior(self, create_block):
        blocks = [
            create_block(0, "Google", 72.0, 100.0, 150.0, 115.0, 12.0),
            create_block(1, "Software Engineer", 72.0, 120.0, 200.0, 135.0, 11.0),
            create_block(2, "• Built query engines", 72.0, 145.0, 300.0, 160.0, 10.0),
            create_block(3, "• Designed schema maps", 72.0, 165.0, 300.0, 180.0, 10.0),
        ]
        
        pipeline = EntryPipeline()
        role_candidates, entries = pipeline.run(blocks)
        
        assert len(entries) > 0
        for entry in entries:
            # Interior is populated by the pipeline pass!
            assert entry.interior is not None
            assert entry.coherence_score > 0.0
            assert len(entry.coherence_signals) > 0

