"""
Tests for entry assembly engine.
"""

from __future__ import annotations

import pytest

from backend.core.entries.assembly import (
    EntryAssemblyEngine,
    VetoSignal,
    check_veto_rules,
    calculate_continuation_penalty,
)
from backend.core.entries.models import RoleCandidate, RoleType
from backend.core.entries.roles import assemble_role_candidates
from backend.models.entities import BoundingBox, Block, Line, Span


# ============================================================================
# VETO RULE TESTS
# ============================================================================

class TestCheckVetoRules:
    """Tests for veto rule detection."""
    
    def test_section_heading_veto(self):
        """Test that section heading triggers hard veto."""
        span = Span(
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=16,
        )
        line = Line(
            line_index=0,
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[span],
        )
        block = Block(
            block_index=0,
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[line],
        )
        
        veto = check_veto_rules(block, None, [], 0)
        assert veto is not None
        assert veto.rule_name == "SECTION_HEADING"
        assert veto.severity == "hard"
    
    def test_large_gap_veto(self):
        """Test that large vertical gap triggers veto."""
        prev_span = Span(
            text="Previous",
            bbox=BoundingBox(x0=0, y0=100, x1=100, y1=120),
            font_size=10,
        )
        prev_line = Line(
            line_index=0,
            text="Previous",
            bbox=BoundingBox(x0=0, y0=100, x1=100, y1=120),
            spans=[prev_span],
        )
        prev_block = Block(
            block_index=0,
            text="Previous",
            bbox=BoundingBox(x0=0, y0=100, x1=100, y1=120),
            lines=[prev_line],
        )
        
        curr_span = Span(
            text="Current",
            bbox=BoundingBox(x0=0, y0=200, x1=100, y1=220),
            font_size=10,
        )
        curr_line = Line(
            line_index=0,
            text="Current",
            bbox=BoundingBox(x0=0, y0=200, x1=100, y1=220),
            spans=[curr_span],
        )
        curr_block = Block(
            block_index=1,
            text="Current",
            bbox=BoundingBox(x0=0, y0=200, x1=100, y1=220),
            lines=[curr_line],
        )
        
        veto = check_veto_rules(curr_block, prev_block, [], 1)
        assert veto is not None
        assert veto.rule_name == "LARGE_GAP"
        assert veto.severity == "hard"
    
    def test_column_boundary_veto(self):
        """Test that column shift triggers veto."""
        prev_span = Span(
            text="Left column",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            font_size=10,
        )
        prev_line = Line(
            line_index=0,
            text="Left column",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            spans=[prev_span],
        )
        prev_block = Block(
            block_index=0,
            text="Left column",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            lines=[prev_line],
        )
        
        curr_span = Span(
            text="Right column",
            bbox=BoundingBox(x0=300, y0=100, x1=400, y1=120),
            font_size=10,
        )
        curr_line = Line(
            line_index=0,
            text="Right column",
            bbox=BoundingBox(x0=300, y0=100, x1=400, y1=120),
            spans=[curr_span],
        )
        curr_block = Block(
            block_index=1,
            text="Right column",
            bbox=BoundingBox(x0=300, y0=100, x1=400, y1=120),
            lines=[curr_line],
        )
        
        veto = check_veto_rules(curr_block, prev_block, [], 1)
        assert veto is not None
        assert veto.rule_name == "COLUMN_BOUNDARY"
        assert veto.severity == "hard"
    
    def test_no_veto_for_normal_continuation(self):
        """Test that normal continuation has no veto."""
        prev_span = Span(
            text="Block 1",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            font_size=10,
        )
        prev_line = Line(
            line_index=0,
            text="Block 1",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            spans=[prev_span],
        )
        prev_block = Block(
            block_index=0,
            text="Block 1",
            bbox=BoundingBox(x0=50, y0=100, x1=150, y1=120),
            lines=[prev_line],
        )
        
        curr_span = Span(
            text="Block 2",
            bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150),
            font_size=10,
        )
        curr_line = Line(
            line_index=0,
            text="Block 2",
            bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150),
            spans=[curr_span],
        )
        curr_block = Block(
            block_index=1,
            text="Block 2",
            bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150),
            lines=[curr_line],
        )
        
        veto = check_veto_rules(curr_block, prev_block, [], 1)
        assert veto is None


# ============================================================================
# CONTINUATION PENALTY TESTS
# ============================================================================

class TestContinuationPenalty:
    """Tests for continuation penalty calculation."""
    
    def test_metadata_to_bullet_penalty(self):
        """Test that metadata-to-content transition applies penalty."""
        date_role = RoleCandidate(
            role_type=RoleType.DATE_RANGE,
            text="2020-2023",
            block_id="block_1",
            confidence=0.95,
            typography_score=0.9,
            lexical_score=0.95,
            contextual_score=0.8,
        )
        bullet_role = RoleCandidate(
            role_type=RoleType.BULLET,
            text="• Achievement",
            block_id="block_2",
            confidence=0.9,
            typography_score=0.85,
            lexical_score=0.88,
            contextual_score=0.9,
        )
        
        penalty = calculate_continuation_penalty(date_role, bullet_role, 10.0)
        # Should apply metadata penalty (0.6) but decay is near 1.0 at 10pt
        assert penalty < 1.0  # Metadata penalty applied
        assert penalty > 0.5  # But not too low
    
    def test_bullet_to_title_penalty(self):
        """Test that bullet-to-title is uncommon (penalty applied)."""
        bullet_role = RoleCandidate(
            role_type=RoleType.BULLET,
            text="• Achievement",
            block_id="block_1",
            confidence=0.9,
            typography_score=0.85,
            lexical_score=0.88,
            contextual_score=0.9,
        )
        title_role = RoleCandidate(
            role_type=RoleType.ROLE_TITLE,
            text="Senior Engineer",
            block_id="block_2",
            confidence=0.8,
            typography_score=0.9,
            lexical_score=0.82,
            contextual_score=0.75,
        )
        
        penalty = calculate_continuation_penalty(bullet_role, title_role, 10.0)
        # Should apply topic shift penalty (0.5)
        assert penalty < 0.6  # Topic penalty applied
    
    def test_distance_decay(self):
        """Test that distance applies decay."""
        role1 = RoleCandidate(
            role_type=RoleType.BULLET,
            text="• Item",
            block_id="block_1",
            confidence=0.9,
            typography_score=0.85,
            lexical_score=0.88,
            contextual_score=0.9,
        )
        role2 = RoleCandidate(
            role_type=RoleType.BULLET,
            text="• Item",
            block_id="block_2",
            confidence=0.9,
            typography_score=0.85,
            lexical_score=0.88,
            contextual_score=0.9,
        )
        
        # Close distance
        close_penalty = calculate_continuation_penalty(role1, role2, 10.0)
        
        # Far distance
        far_penalty = calculate_continuation_penalty(role1, role2, 100.0)
        
        # Far should be lower due to decay
        assert far_penalty < close_penalty


# ============================================================================
# ENTRY ASSEMBLY ENGINE TESTS
# ============================================================================

class TestEntryAssemblyEngine:
    """Tests for entry assembly engine."""
    
    @pytest.fixture
    def sample_blocks_with_roles(self):
        """Create sample blocks with detected roles."""
        # Create typical entry structure
        blocks = []
        
        # Block 0: Title
        title_span = Span(
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
            font_size=14,
        )
        title_line = Line(
            line_index=0,
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
            spans=[title_span],
        )
        title_block = Block(
            block_index=0,
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=50, y0=100, x1=250, y1=120),
            lines=[title_line],
        )
        blocks.append(title_block)
        
        # Block 1: Org
        org_span = Span(
            text="Google",
            bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
            font_size=11,
        )
        org_line = Line(
            line_index=0,
            text="Google",
            bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
            spans=[org_span],
        )
        org_block = Block(
            block_index=1,
            text="Google",
            bbox=BoundingBox(x0=50, y0=125, x1=150, y1=140),
            lines=[org_line],
        )
        blocks.append(org_block)
        
        # Block 2: Date
        date_span = Span(
            text="2020 - 2023",
            bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
            font_size=10,
        )
        date_line = Line(
            line_index=0,
            text="2020 - 2023",
            bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
            spans=[date_span],
        )
        date_block = Block(
            block_index=2,
            text="2020 - 2023",
            bbox=BoundingBox(x0=50, y0=145, x1=200, y1=155),
            lines=[date_line],
        )
        blocks.append(date_block)
        
        # Block 3: Bullet
        bullet_span = Span(
            text="• Led team of 5 engineers",
            bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
            font_size=10,
        )
        bullet_line = Line(
            line_index=0,
            text="• Led team of 5 engineers",
            bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
            spans=[bullet_span],
        )
        bullet_block = Block(
            block_index=3,
            text="• Led team of 5 engineers",
            bbox=BoundingBox(x0=60, y0=160, x1=350, y1=175),
            lines=[bullet_line],
        )
        blocks.append(bullet_block)
        
        return blocks
    
    def test_engine_initialization(self, sample_blocks_with_roles):
        """Test engine initialization."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        assert engine.blocks == sample_blocks_with_roles
        assert engine.role_candidates == role_candidates
        assert len(engine.roles_by_block) > 0
    
    def test_find_entry_anchors(self, sample_blocks_with_roles):
        """Test anchor finding."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        anchors = engine._find_entry_anchors()
        
        # Should find title as anchor
        assert len(anchors) > 0
        assert 0 in anchors  # Title block is first
    
    def test_extend_entry_from_anchor(self, sample_blocks_with_roles):
        """Test entry extension from anchor."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        entry = engine._extend_entry_from_anchor(0, set())
        
        # Should have collected multiple blocks
        assert len(entry.block_ownership) > 1
        
        # Should have role types
        assert len(entry.role_title_roles) > 0
    
    def test_score_boundary(self, sample_blocks_with_roles):
        """Test boundary scoring."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        entry = engine._extend_entry_from_anchor(0, set())
        score = engine._score_boundary(entry)
        
        # Score should be reasonable (0.5-0.95 range)
        assert 0.0 <= score <= 1.0
    
    def test_detect_ambiguities(self, sample_blocks_with_roles):
        """Test ambiguity detection."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        entry = engine._extend_entry_from_anchor(0, set())
        markers = engine._detect_ambiguities(entry)
        
        # Should have some markers (or empty list)
        assert isinstance(markers, list)
    
    def test_full_assembly_workflow(self, sample_blocks_with_roles):
        """Test complete assembly workflow."""
        role_candidates = assemble_role_candidates(sample_blocks_with_roles)
        engine = EntryAssemblyEngine(sample_blocks_with_roles, role_candidates)
        
        entries = engine.assemble()
        
        # Should have produced entries
        assert len(entries) > 0
        
        # Entries should have boundaries scored
        for entry in entries:
            assert entry.boundary_confidence >= 0.0
            assert entry.boundary_confidence <= 1.0
            assert isinstance(entry.ambiguity_markers, list)


class TestAssemblyHardenings:
    """Real-data inspired integration tests for robust layout and assembly features."""
    
    def test_dynamic_section_id_resolution(self):
        """Test that entry is mapped to its preceding section heading ID dynamically."""
        # Create sequence of blocks representing a section heading followed by a job title
        blocks = []
        
        # Block 0: Section Heading
        heading_span = Span(text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), font_size=14)
        heading_line = Line(line_index=0, text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), spans=[heading_span])
        heading_block = Block(block_index=0, text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), lines=[heading_line])
        blocks.append(heading_block)
        
        # Block 1: Role Title
        title_span = Span(text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), font_size=12)
        title_line = Line(line_index=0, text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), spans=[title_span])
        title_block = Block(block_index=1, text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), lines=[title_line])
        blocks.append(title_block)
        
        # Run role candidate detection
        roles = assemble_role_candidates(blocks)
        
        # Assemble
        engine = EntryAssemblyEngine(blocks, roles)
        entries = engine.assemble()
        
        assert len(entries) == 1
        # The section_id should be dynamically resolved to "section_work_experience"
        assert entries[0].section_id == "section_work_experience"
        
    def test_residual_block_ownership_pass(self):
        """Test that unowned blocks are associated with nearest preceding entry in same section."""
        blocks = []
        
        # Block 0: Section Heading
        heading_span = Span(text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), font_size=14)
        heading_line = Line(line_index=0, text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), spans=[heading_span])
        heading_block = Block(block_index=0, text="Work Experience", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), lines=[heading_line])
        blocks.append(heading_block)
        
        # Block 1: Role Title (anchor)
        title_span = Span(text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), font_size=12)
        title_line = Line(line_index=0, text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), spans=[title_span])
        title_block = Block(block_index=1, text="Software Engineer", bbox=BoundingBox(x0=50, y0=90, x1=150, y1=110), lines=[title_line])
        blocks.append(title_block)
        
        # Block 2: Date range (usually in anchor or extended, but let's make it have no role to test residual ownership!)
        date_span = Span(text="2020 - 2022", bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150), font_size=10)
        date_line = Line(line_index=0, text="2020 - 2022", bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150), spans=[date_span])
        date_block = Block(block_index=2, text="2020 - 2022", bbox=BoundingBox(x0=50, y0=130, x1=150, y1=150), lines=[date_line])
        blocks.append(date_block)
        
        # Manually create role candidates ONLY for Block 1 (anchor)
        roles = [
            RoleCandidate(
                role_type=RoleType.ROLE_TITLE,
                text="Software Engineer",
                block_id=title_block.block_id,
                confidence=0.9,
                typography_score=0.8,
                lexical_score=0.8,
                contextual_score=0.0
            )
        ]
        
        # Assemble
        engine = EntryAssemblyEngine(blocks, roles)
        entries = engine.assemble()
        
        assert len(entries) == 1
        # Block 2 (which had no roles and was not extended initially because it had no role candidates)
        # should now be owned in block_ownership via the residual pass!
        assert "2" in entries[0].block_ownership
        assert entries[0].block_ownership["2"] > 0.0
        assert entries[0].end_block_index == 2


class TestContinuationDynamics:
    """Tests covering ContinuationState, EMA momentum, streaks, lookback recovery, and next-anchor vetoes."""
    
    def test_continuation_momentum_ema_and_floor(self):
        """Test that momentum correctly uses EMA decay and stops only when dropping below soft floor."""
        from backend.models.entities import Block, Line, Span, BoundingBox
        from backend.core.entries.models import RoleCandidate, RoleType
        from backend.core.entries.assembly import EntryAssemblyEngine
        
        blocks = []
        
        # Block 0: Anchor (high confidence role)
        anchor_span = Span(text="Senior Developer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), font_size=12)
        anchor_line = Line(line_index=0, text="Senior Developer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), spans=[anchor_span])
        anchor_block = Block(block_index=0, text="Senior Developer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), lines=[anchor_line])
        blocks.append(anchor_block)
        
        # Block 1: Decent content block (good gap and same indent)
        b1_span = Span(text="Worked on core API services", bbox=BoundingBox(x0=50, y0=80, x1=250, y1=95), font_size=10)
        b1_line = Line(line_index=0, text="Worked on core API services", bbox=BoundingBox(x0=50, y0=80, x1=250, y1=95), spans=[b1_span])
        b1_block = Block(block_index=1, text="Worked on core API services", bbox=BoundingBox(x0=50, y0=80, x1=250, y1=95), lines=[b1_line])
        blocks.append(b1_block)
        
        # Block 2: Extremely weak block (huge gap and massive shift) to force momentum below floor
        b2_span = Span(text="Out of context weak text", bbox=BoundingBox(x0=200, y0=140, x1=350, y1=155), font_size=8)
        b2_line = Line(line_index=0, text="Out of context weak text", bbox=BoundingBox(x0=200, y0=140, x1=350, y1=155), spans=[b2_span])
        b2_block = Block(block_index=2, text="Out of context weak text", bbox=BoundingBox(x0=200, y0=140, x1=350, y1=155), lines=[b2_line])
        blocks.append(b2_block)
        
        roles = [
            RoleCandidate(
                role_type=RoleType.ROLE_TITLE,
                text="Senior Developer",
                block_id=anchor_block.block_id,
                confidence=0.9,
                typography_score=0.8,
                lexical_score=0.8,
                contextual_score=0.0
            )
        ]
        
        engine = EntryAssemblyEngine(blocks, roles)
        entries = engine.assemble()
        
        assert len(entries) == 1
        entry = entries[0]
        # Should attach Block 1 because it's good and keeps momentum high
        assert "1" in entry.block_ownership
        # Should reject Block 2 because of momentum depletion
        assert "2" not in entry.block_ownership
        assert entry.end_block_index == 1
        
    def test_streak_bonuses_bullet_run(self):
        """Test that bullet runs build streaks that sustain attachment through average gaps."""
        from backend.models.entities import Block, Line, Span, BoundingBox
        from backend.core.entries.models import RoleCandidate, RoleType
        from backend.core.entries.assembly import EntryAssemblyEngine
        
        blocks = []
        
        # Block 0: Anchor
        anchor_span = Span(text="Software Engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), font_size=12)
        anchor_line = Line(line_index=0, text="Software Engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), spans=[anchor_span])
        anchor_block = Block(block_index=0, text="Software Engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), lines=[anchor_line])
        blocks.append(anchor_block)
        
        # Block 1: Bullet 1
        b1_span = Span(text="• Bullet number one", bbox=BoundingBox(x0=60, y0=80, x1=200, y1=95), font_size=10)
        b1_line = Line(line_index=0, text="• Bullet number one", bbox=BoundingBox(x0=60, y0=80, x1=200, y1=95), spans=[b1_span])
        b1_block = Block(block_index=1, text="• Bullet number one", bbox=BoundingBox(x0=60, y0=80, x1=200, y1=95), lines=[b1_line])
        blocks.append(b1_block)
        
        # Block 2: Bullet 2
        b2_span = Span(text="• Bullet number two", bbox=BoundingBox(x0=60, y0=110, x1=200, y1=125), font_size=10)
        b2_line = Line(line_index=0, text="• Bullet number two", bbox=BoundingBox(x0=60, y0=110, x1=200, y1=125), spans=[b2_span])
        b2_block = Block(block_index=2, text="• Bullet number two", bbox=BoundingBox(x0=60, y0=110, x1=200, y1=125), lines=[b2_line])
        blocks.append(b2_block)
        
        # Block 3: Bullet 3 (slightly wider gap, but should continue due to bullet chain streak)
        b3_span = Span(text="• Bullet number three", bbox=BoundingBox(x0=60, y0=145, x1=200, y1=160), font_size=10)
        b3_line = Line(line_index=0, text="• Bullet number three", bbox=BoundingBox(x0=60, y0=145, x1=200, y1=160), spans=[b3_span])
        b3_block = Block(block_index=3, text="• Bullet number three", bbox=BoundingBox(x0=60, y0=145, x1=200, y1=160), lines=[b3_line])
        blocks.append(b3_block)
        
        roles = [
            RoleCandidate(
                role_type=RoleType.ROLE_TITLE,
                text="Software Engineer",
                block_id=anchor_block.block_id,
                confidence=0.9,
                typography_score=0.8,
                lexical_score=0.8,
                contextual_score=0.0
            )
        ]
        
        engine = EntryAssemblyEngine(blocks, roles)
        entries = engine.assemble()
        
        assert len(entries) == 1
        entry = entries[0]
        # Should perfectly attach all 3 bullets including B3 because of streak bonuses
        assert "1" in entry.block_ownership
        assert "2" in entry.block_ownership
        assert "3" in entry.block_ownership
        assert entry.end_block_index == 3
        
    def test_next_anchor_veto_hard_stop(self):
        """Test that continuation terminates immediately if hitting another high-confidence anchor block."""
        from backend.models.entities import Block, Line, Span, BoundingBox
        from backend.core.entries.models import RoleCandidate, RoleType
        from backend.core.entries.assembly import EntryAssemblyEngine
        
        blocks = []
        
        # Block 0: Anchor 1
        a1_span = Span(text="Software Intern", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), font_size=12)
        a1_line = Line(line_index=0, text="Software Intern", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), spans=[a1_span])
        a1_block = Block(block_index=0, text="Software Intern", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=65), lines=[a1_line])
        blocks.append(a1_block)
        
        # Block 1: Mid content block
        b1_span = Span(text="Worked on core services", bbox=BoundingBox(x0=50, y0=80, x1=200, y1=95), font_size=10)
        b1_line = Line(line_index=0, text="Worked on core services", bbox=BoundingBox(x0=50, y0=80, x1=200, y1=95), spans=[b1_span])
        b1_block = Block(block_index=1, text="Worked on core services", bbox=BoundingBox(x0=50, y0=80, x1=200, y1=95), lines=[b1_line])
        blocks.append(b1_block)
        
        # Block 2: Anchor 2 (Next job title - high confidence anchor)
        a2_span = Span(text="Senior Architect", bbox=BoundingBox(x0=50, y0=115, x1=150, y1=130), font_size=12)
        a2_line = Line(line_index=0, text="Senior Architect", bbox=BoundingBox(x0=50, y0=115, x1=150, y1=130), spans=[a2_span])
        a2_block = Block(block_index=2, text="Senior Architect", bbox=BoundingBox(x0=50, y0=115, x1=150, y1=130), lines=[a2_line])
        blocks.append(a2_block)
        
        roles = [
            RoleCandidate(
                role_type=RoleType.ROLE_TITLE,
                text="Software Intern",
                block_id=a1_block.block_id,
                confidence=0.9,
                typography_score=0.8,
                lexical_score=0.8,
                contextual_score=0.0
            ),
            RoleCandidate(
                role_type=RoleType.ROLE_TITLE,
                text="Senior Architect",
                block_id=a2_block.block_id,
                confidence=0.95,
                typography_score=0.9,
                lexical_score=0.9,
                contextual_score=0.0
            )
        ]
        
        engine = EntryAssemblyEngine(blocks, roles)
        entries = engine.assemble()
        
        # Should assemble two separate entries
        assert len(entries) == 2
        
        entry1 = entries[0]
        # Entry 1 should stop BEFORE Block 2 and not encroach
        assert "1" in entry1.block_ownership
        assert "2" not in entry1.block_ownership
        assert entry1.end_block_index == 1

