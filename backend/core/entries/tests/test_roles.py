"""
Tests for role candidate detection.
"""

from __future__ import annotations

import pytest

from backend.core.entries.models import RoleType
from backend.core.entries.roles import (
    assemble_role_candidates,
    detect_bullet,
    detect_date_range,
    detect_organization,
    detect_role_title,
    detect_section_heading,
)
from backend.models.entities import BoundingBox, Block, Line, Span


# ============================================================================
# ORGANIZATION DETECTION TESTS
# ============================================================================

class TestDetectOrganization:
    """Tests for organization detection."""
    
    def test_detect_google(self, sample_blocks):
        """Test detection of Google."""
        result = detect_organization(sample_blocks[1], sample_blocks)
        
        assert result is not None
        assert result.role_type == RoleType.ORGANIZATION
        assert "google" in result.text.lower()
        assert result.confidence > 0.5
        assert "exact_keyword_match" in result.reasoning_signals
    
    def test_detect_stanford(self):
        """Test detection of Stanford."""
        block_span = Span(
            text="Stanford University",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=11,
        )
        block_line = Line(
            line_index=0,
            text="Stanford University",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Stanford University",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        context_span = Span(
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
            font_size=10,
        )
        context_line = Line(
            line_index=0,
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
            spans=[context_span],
        )
        context = [
            Block(
                block_index=1,
                text="context",
                bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
                lines=[context_line],
            )
        ]
        
        result = detect_organization(block, context)
        assert result is not None
        assert result.role_type == RoleType.ORGANIZATION
        assert "stanford" in result.text.lower()
    
    def test_detect_org_with_suffix(self):
        """Test detection of organization with Inc/LLC suffix."""
        block_span = Span(
            text="Acme Corporation",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=11,
        )
        block_line = Line(
            line_index=0,
            text="Acme Corporation",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Acme Corporation",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_organization(block, [])
        assert result is not None
        assert result.role_type == RoleType.ORGANIZATION
        assert result.confidence == 0.5  # Generic suffix
    
    def test_org_none_for_non_org(self):
        """Test that non-org blocks return None."""
        block_span = Span(
            text="Led a team of engineers",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=10,
        )
        block_line = Line(
            line_index=0,
            text="Led a team of engineers",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Led a team of engineers",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_organization(block, [])
        assert result is None
    
    def test_org_typography_score(self):
        """Test organization typography scoring."""
        # Large font block (bad for org)
        large_span = Span(
            text="Google",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=18,
        )
        large_line = Line(
            line_index=0,
            text="Google",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[large_span],
        )
        large_block = Block(
            block_index=0,
            text="Google",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[large_line],
        )
        
        context_span = Span(
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
            font_size=10,
        )
        context_line = Line(
            line_index=0,
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
            spans=[context_span],
        )
        context = [
            Block(
                block_index=1,
                text="context",
                bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
                lines=[context_line],
            )
        ]
        
        # Should have low score because org is larger than context
        from backend.core.entries.roles import org_typography_score
        score = org_typography_score(large_block, context)
        assert score < 0.5


# ============================================================================
# ROLE_TITLE DETECTION TESTS
# ============================================================================

class TestDetectRoleTitle:
    """Tests for role title detection."""
    
    def test_detect_senior_engineer(self, sample_blocks):
        """Test detection of Senior Software Engineer."""
        result = detect_role_title(sample_blocks[0], sample_blocks)
        
        assert result is not None
        assert result.role_type == RoleType.ROLE_TITLE
        assert "senior" in result.text.lower() or "engineer" in result.text.lower()
        assert result.confidence > 0.5
        assert "seniority_keywords" in result.reasoning_signals
    
    def test_detect_manager_title(self):
        """Test detection of Manager."""
        block_span = Span(
            text="Product Manager",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=13,
            font_name="Helvetica-Bold",
        )
        block_line = Line(
            line_index=0,
            text="Product Manager",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Product Manager",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        context_span = Span(
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=30),
            font_size=10,
        )
        context_line = Line(
            line_index=0,
            text="context",
            bbox=BoundingBox(x0=0, y0=20, x1=100, y1=30),
            spans=[context_span],
        )
        context = [
            Block(
                block_index=1,
                text="context",
                bbox=BoundingBox(x0=0, y0=20, x1=100, y1=30),
                lines=[context_line],
            )
        ]
        
        result = detect_role_title(block, context)
        assert result is not None
        assert result.role_type == RoleType.ROLE_TITLE
        assert "manager" in result.text.lower()
    
    def test_detect_degree_title(self):
        """Test detection of degree (Bachelor of Science)."""
        block_span = Span(
            text="Bachelor of Science",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=11,
        )
        block_line = Line(
            line_index=0,
            text="Bachelor of Science",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Bachelor of Science",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_role_title(block, [])
        assert result is not None
        assert result.role_type == RoleType.ROLE_TITLE
        assert "bachelor" in result.text.lower()
    
    def test_title_case_detection(self):
        """Test title case heuristic."""
        block_span = Span(
            text="Senior Software Engineer",  # Title case
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=12,
        )
        block_line = Line(
            line_index=0,
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Senior Software Engineer",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_role_title(block, [])
        assert result is not None
        assert result.role_type == RoleType.ROLE_TITLE
    
    def test_title_none_for_non_title(self):
        """Test that non-title blocks return None."""
        block_span = Span(
            text="worked on various projects",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=10,
        )
        block_line = Line(
            line_index=0,
            text="worked on various projects",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="worked on various projects",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_role_title(block, [])
        assert result is None


# ============================================================================
# DATE_RANGE DETECTION TESTS
# ============================================================================

class TestDetectDateRange:
    """Tests for date range detection."""
    
    def test_detect_year_range(self, sample_blocks):
        """Test detection of year range (2020 - 2023)."""
        result = detect_date_range(sample_blocks[2])
        
        assert result is not None
        assert result.role_type == RoleType.DATE_RANGE
        assert "2020" in result.text
        assert "2023" in result.text
        assert result.confidence >= 0.95
    
    def test_detect_month_year_range(self):
        """Test detection of month/year range (1/2020 - 3/2023)."""
        block = Block(
            block_index=0,
            text="1/2020 - 3/2023",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_date_range(block)
        assert result is not None
        assert result.role_type == RoleType.DATE_RANGE
        assert "1/2020" in result.text
        assert "3/2023" in result.text
        assert result.confidence >= 0.95
    
    def test_detect_present_keyword(self):
        """Test detection of 'Present' keyword."""
        block = Block(
            block_index=0,
            text="2020 - Present",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_date_range(block)
        assert result is not None
        assert result.role_type == RoleType.DATE_RANGE
        assert result.confidence >= 0.85
    
    def test_detect_current_keyword(self):
        """Test detection of 'Current' keyword."""
        block = Block(
            block_index=0,
            text="August 2022 - Current",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_date_range(block)
        assert result is not None
        assert "current" in result.text.lower()
    
    def test_detect_single_year(self):
        """Test detection of single year (lower confidence)."""
        block = Block(
            block_index=0,
            text="2018",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_date_range(block)
        assert result is not None
        assert result.role_type == RoleType.DATE_RANGE
        assert result.confidence == 0.7  # Lower confidence for single year
        assert "SINGLE_YEAR_AMBIGUOUS" in result.ambiguity_markers
    
    def test_date_none_for_non_date(self):
        """Test that non-date blocks return None."""
        block = Block(
            block_index=0,
            text="no date here",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_date_range(block)
        assert result is None


# ============================================================================
# BULLET DETECTION TESTS
# ============================================================================

class TestDetectBullet:
    """Tests for bullet point detection."""
    
    def test_detect_bullet_marker_dash(self, sample_blocks):
        """Test detection of bullet with dash marker."""
        result = detect_bullet(sample_blocks[3])
        
        assert result is not None
        assert result.role_type == RoleType.BULLET
        assert "•" in sample_blocks[3].text or "-" in sample_blocks[3].text
        assert result.confidence >= 0.9
    
    def test_detect_bullet_marker_dash_variant(self):
        """Test detection of bullet with - marker."""
        block = Block(
            block_index=0,
            text="- Implemented new feature",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_bullet(block)
        assert result is not None
        assert result.role_type == RoleType.BULLET
        assert result.confidence >= 0.9
    
    def test_detect_numbered_bullet(self):
        """Test detection of numbered bullet."""
        block = Block(
            block_index=0,
            text="1. First achievement",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_bullet(block)
        assert result is not None
        assert result.role_type == RoleType.BULLET
        assert result.confidence >= 0.9
    
    def test_bullet_none_for_non_bullet(self):
        """Test that non-bullet blocks return None."""
        block = Block(
            block_index=0,
            text="This is just regular text without a bullet marker",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
        )
        
        result = detect_bullet(block)
        assert result is None


# ============================================================================
# SECTION_HEADING DETECTION TESTS
# ============================================================================

class TestDetectSectionHeading:
    """Tests for section heading detection."""
    
    def test_detect_experience_heading(self):
        """Test detection of EXPERIENCE heading."""
        block_span = Span(
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=16,
            font_name="Helvetica-Bold",
        )
        block_line = Line(
            line_index=0,
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="EXPERIENCE",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_section_heading(block)
        assert result is not None
        assert result.role_type == RoleType.SECTION_HEADING
        assert result.confidence >= 0.95
    
    def test_detect_education_heading(self):
        """Test detection of EDUCATION heading."""
        block_span = Span(
            text="EDUCATION",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=16,
            font_name="Helvetica-Bold",
        )
        block_line = Line(
            line_index=0,
            text="EDUCATION",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="EDUCATION",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_section_heading(block)
        assert result is not None
        assert result.role_type == RoleType.SECTION_HEADING
    
    def test_detect_skills_heading(self):
        """Test detection of SKILLS heading."""
        block_span = Span(
            text="SKILLS",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=16,
            font_name="Helvetica-Bold",
        )
        block_line = Line(
            line_index=0,
            text="SKILLS",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="SKILLS",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_section_heading(block)
        assert result is not None
        assert result.role_type == RoleType.SECTION_HEADING
    
    def test_heading_none_for_non_heading(self):
        """Test that non-heading blocks return None."""
        block_span = Span(
            text="Regular text content",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            font_size=10,
        )
        block_line = Line(
            line_index=0,
            text="Regular text content",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            spans=[block_span],
        )
        block = Block(
            block_index=0,
            text="Regular text content",
            bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            lines=[block_line],
        )
        
        result = detect_section_heading(block)
        assert result is None


# ============================================================================
# ASSEMBLY TESTS
# ============================================================================

class TestAssembleRoleCandidates:
    """Tests for role candidate assembly."""
    
    def test_assemble_typical_entry(self, sample_blocks):
        """Test assembly of typical entry blocks."""
        candidates = assemble_role_candidates(sample_blocks)
        
        # Should detect: title, org, date, bullet
        assert len(candidates) == 4
        
        # Verify role types
        role_types = [c.role_type for c in candidates]
        assert RoleType.ROLE_TITLE in role_types
        assert RoleType.ORGANIZATION in role_types
        assert RoleType.DATE_RANGE in role_types
        assert RoleType.BULLET in role_types
    
    def test_assemble_with_section_heading(self, sample_blocks, section_blocks):
        """Test assembly that includes section heading."""
        combined_blocks = section_blocks + sample_blocks
        candidates = assemble_role_candidates(combined_blocks)
        
        # Should detect section heading first
        assert candidates[0].role_type == RoleType.SECTION_HEADING
        assert candidates[0].text.lower() == "experience"
    
    def test_assemble_empty_blocks(self):
        """Test assembly with empty block list."""
        candidates = assemble_role_candidates([])
        assert len(candidates) == 0
    
    def test_assemble_blocks_with_no_roles(self):
        """Test assembly of blocks with no detectable roles."""
        blocks = [
            Block(
                block_index=0,
                text="Some random text",
                bbox=BoundingBox(x0=0, y0=0, x1=100, y1=20),
            ),
            Block(
                block_index=1,
                text="More random text",
                bbox=BoundingBox(x0=0, y0=20, x1=100, y1=40),
            ),
        ]
        
        candidates = assemble_role_candidates(blocks)
        # Should have no candidates since no roles detected
        assert len(candidates) == 0
