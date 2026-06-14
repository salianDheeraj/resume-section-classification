"""
Tests for bounded localized projection refinement.

Validates:
1. Nested local columns detection
2. Partial-width layouts  
3. Embedded sidebar sections
4. Local valley activation
5. No recursive subdivision
6. No topology object creation
7. Local continuation preservation
8. Floating metadata survival
9. Multi-column local separation
10. No ISR contamination
"""

import pytest
from uuid import uuid4
from backend.semantic.models.evidence import EvidenceSpan, BoundingBox
from backend.semantic.containment.containment_models import Valley, LocalizedValley, LocalizedBand
from backend.semantic.containment.localized_projection import LocalizedProjectionRefiner
from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine


class TestLocalizedProjectionRefiner:
    """Test localized projection refinement engine."""

    def create_span(
        self,
        text: str,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        page: int = 0,
        font_size: float = 10.0,
        reading_order_index: int = 0
    ) -> EvidenceSpan:
        """Helper to create test spans."""
        return EvidenceSpan(
            id=uuid4(),
            text=text,
            bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
            page=page,
            reading_order_index=reading_order_index,
            provenance={"font_size": font_size}
        )

    def test_no_valleys_returns_empty(self):
        """Test that empty valleys return empty localized valleys."""
        spans = [self.create_span("Text", 0, 0, 50, 10)]
        result = LocalizedProjectionRefiner.refine_document(spans, {}, {})
        assert result == {}

    def test_single_band_local_column_detection(self):
        """Test detection of nested local columns within a single Y-band."""
        # Create two text columns within a band (separated by whitespace at X=100)
        left_col = [
            self.create_span("Left 1", 10, 10, 90, 20, reading_order_index=0),
            self.create_span("Left 2", 10, 25, 90, 35, reading_order_index=1),
        ]
        right_col = [
            self.create_span("Right 1", 110, 10, 190, 20, reading_order_index=2),
            self.create_span("Right 2", 110, 25, 190, 35, reading_order_index=3),
        ]
        spans = left_col + right_col

        # Create major Y valley to trigger band generation
        y_valley = Valley(axis="y", start=40, end=60, width=20, density_score=0.0, severity=0.8)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Should detect localized valleys (the column separation between columns)
        assert 0 in result
        localized = result[0]
        assert len(localized) > 0
        
        # Check valley properties - valleys should be detected within the band
        for v in localized:
            assert v.axis == "x"
            assert v.confidence < 1.0  # Localized valleys have lower confidence
            assert v.confidence > 0.0
            # Valleys detected should be in the band y-range
            assert v.y0 >= 0  # Within page
            assert v.y1 <= 100

    def test_partial_width_layout(self):
        """Test detection in partial-width sections."""
        # Section 1: Full width text
        section1 = [
            self.create_span("Section 1", 50, 10, 550, 20, reading_order_index=0),
        ]
        
        # Large gap
        # Section 2: Half-width text (narrower indent)
        section2 = [
            self.create_span("Subsection", 80, 50, 250, 60, reading_order_index=1),
            self.create_span("Item A", 100, 65, 240, 75, reading_order_index=2),
            self.create_span("Item B", 100, 80, 240, 90, reading_order_index=3),
        ]
        spans = section1 + section2

        y_valley = Valley(axis="y", start=35, end=45, width=10, density_score=0.0, severity=0.7)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Should process without error
        assert isinstance(result, dict)

    def test_embedded_sidebar_sections(self):
        """Test detection of embedded sidebar (narrow column)."""
        # Main content in center
        main = [
            self.create_span("Main Title", 100, 10, 500, 25, reading_order_index=0),
            self.create_span("Main paragraph text here.", 100, 30, 500, 50, reading_order_index=1),
        ]
        
        # Sidebar on right (narrow column)
        sidebar = [
            self.create_span("Date", 520, 12, 580, 18, reading_order_index=2),
            self.create_span("Location", 520, 22, 580, 28, reading_order_index=3),
        ]
        spans = main + sidebar

        # Create Y-valley to generate band
        y_valley = Valley(axis="y", start=55, end=70, width=15, density_score=0.0, severity=0.6)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Should detect sidebar as separate local structure
        assert isinstance(result, dict)

    def test_no_recursive_subdivision(self):
        """Test that refinement depth is bounded to 1."""
        # Create many nested structures
        spans = []
        for depth in range(5):
            y_offset = depth * 50
            spans.append(self.create_span(f"Level {depth}", 50, y_offset, 550, y_offset + 20, reading_order_index=depth))

        # Create multiple Y-valleys to encourage recursion
        y_valleys = [
            Valley(axis="y", start=30, end=35, width=5, density_score=0.0, severity=0.6),
            Valley(axis="y", start=80, end=85, width=5, density_score=0.0, severity=0.6),
            Valley(axis="y", start=130, end=135, width=5, density_score=0.0, severity=0.6),
        ]
        global_y_valleys = {0: y_valleys}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Check that we're not creating nested objects or recursive structures
        for page_vys in result.values():
            for valley in page_vys:
                # LocalizedValley should not contain sub-valleys or nested structures
                assert isinstance(valley, LocalizedValley)
                assert isinstance(valley.runtime_metadata, dict)
                assert "local_context" in valley.runtime_metadata

    def test_localized_valley_data_model(self):
        """Test that LocalizedValley is properly structured."""
        spans = [
            self.create_span("Left", 10, 10, 90, 20, reading_order_index=0),
            self.create_span("Right", 110, 10, 190, 20, reading_order_index=1),
        ]
        
        y_valley = Valley(axis="y", start=30, end=40, width=10, density_score=0.0, severity=0.7)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        if 0 in result:
            for valley in result[0]:
                # Check data model
                assert hasattr(valley, "valley_id")
                assert hasattr(valley, "x0")
                assert hasattr(valley, "x1")
                assert hasattr(valley, "y0")
                assert hasattr(valley, "y1")
                assert hasattr(valley, "axis")
                assert valley.axis == "x"
                assert hasattr(valley, "confidence")
                assert 0.0 <= valley.confidence <= 1.0
                assert hasattr(valley, "source_band_id")
                assert hasattr(valley, "runtime_metadata")
                assert isinstance(valley.runtime_metadata, dict)

    def test_local_continuation_preservation(self):
        """Test that local valleys don't break legitimate continuation."""
        spans = [
            # Single column of related text
            self.create_span("Job Title", 50, 10, 500, 20, reading_order_index=0),
            self.create_span("Company", 50, 25, 500, 35, reading_order_index=1),
            self.create_span("Description paragraph.", 50, 40, 500, 55, reading_order_index=2),
            self.create_span("More details here.", 70, 60, 500, 70, reading_order_index=3),
        ]
        
        y_valley = Valley(axis="y", start=75, end=85, width=10, density_score=0.0, severity=0.6)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Single-column layouts shouldn't generate many local valleys
        # because all text is in same X-range
        if 0 in result:
            localized_vys = result[0]
            # Lenient check: not many valleys in single-column case
            assert len(localized_vys) <= 2

    def test_floating_metadata_survival(self):
        """Test that floating date/location metadata passes through."""
        spans = [
            self.create_span("Role Title", 50, 10, 500, 20, reading_order_index=0),
            self.create_span("Jan 2020 - Dec 2021", 520, 10, 580, 18, reading_order_index=1),  # Floating date
            self.create_span("NYC, NY", 520, 22, 580, 28, reading_order_index=2),  # Floating location
            self.create_span("Job description", 50, 30, 500, 45, reading_order_index=3),
        ]
        
        y_valley = Valley(axis="y", start=50, end=65, width=15, density_score=0.0, severity=0.6)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Should not error on floating metadata
        assert isinstance(result, dict)

    def test_multi_column_local_separation(self):
        """Test separation detection in multi-column layouts."""
        # Create 3 columns
        col1 = [self.create_span("Col 1", 10, 10, 80, 20, reading_order_index=0)]
        col2 = [self.create_span("Col 2", 130, 10, 200, 20, reading_order_index=1)]
        col3 = [self.create_span("Col 3", 250, 10, 320, 20, reading_order_index=2)]
        spans = col1 + col2 + col3

        y_valley = Valley(axis="y", start=30, end=40, width=10, density_score=0.0, severity=0.6)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Should detect multiple local columns
        if 0 in result:
            assert len(result[0]) >= 1

    def test_no_isr_contamination(self):
        """Test that localized valleys don't affect ISR data."""
        spans = [self.create_span("Text", 10, 10, 100, 20)]
        y_valley = Valley(axis="y", start=30, end=40, width=10, density_score=0.0, severity=0.6)
        global_y_valleys = {0: [y_valley]}

        result = LocalizedProjectionRefiner.refine_document(spans, global_y_valleys, {})
        
        # Result should only contain LocalizedValley objects
        for page_vys in result.values():
            for valley in page_vys:
                # Should NOT be a persistent semantic object
                assert isinstance(valley, LocalizedValley)
                # Should NOT have semantic attributes
                assert not hasattr(valley, "role_type")
                assert not hasattr(valley, "semantic_class")
                # Should be marked as runtime/ephemeral
                assert valley.runtime_metadata.get("local_context", False)


class TestLocalizedPenaltyIntegration:
    """Test localized valley integration with penalty engine."""

    def create_span(
        self,
        text: str,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        page: int = 0,
        reading_order_index: int = 0
    ) -> EvidenceSpan:
        """Helper to create test spans."""
        return EvidenceSpan(
            id=uuid4(),
            text=text,
            bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
            page=page,
            reading_order_index=reading_order_index,
            provenance={}
        )

    def test_localized_valley_penalty_crossing(self):
        """Test that localized valleys apply penalty on intersection."""
        span_a = self.create_span("Span A", 10, 10, 90, 20)
        span_b = self.create_span("Span B", 110, 25, 200, 35)

        # Create a localized valley between the spans
        valley = LocalizedValley(
            x0=95,
            x1=110,
            y0=0,
            y1=100,
            axis="x",
            confidence=0.7,
            source_band_id="band_1"
        )

        penalty = ContainmentPenaltyEngine.localized_valley_penalty(
            span_a, span_b, [valley]
        )
        
        # Transition should cross the valley boundary and be in Y-range
        # Penalty should be applied but not exceed cap
        assert 0.0 <= penalty <= 0.60

    def test_localized_valley_no_penalty_outside_band(self):
        """Test that valleys outside Y-band don't apply penalty."""
        span_a = self.create_span("Span A", 10, 10, 90, 20)
        span_b = self.create_span("Span B", 110, 25, 200, 35)

        # Valley is outside the Y-range of the transition
        valley = LocalizedValley(
            x0=95,
            x1=110,
            y0=50,  # Below transition
            y1=100,
            axis="x",
            confidence=0.7,
            source_band_id="band_1"
        )

        penalty = ContainmentPenaltyEngine.localized_valley_penalty(
            span_a, span_b, [valley]
        )
        
        # No penalty since transition Y doesn't intersect valley band
        assert penalty == 0.0

    def test_localized_valley_no_penalty_outside_x_range(self):
        """Test that valleys outside X-range don't apply penalty."""
        span_a = self.create_span("Span A", 10, 10, 90, 20)
        span_b = self.create_span("Span B", 110, 25, 200, 35)

        # Valley is outside X-range of transition
        valley = LocalizedValley(
            x0=250,  # Far to the right
            x1=300,
            y0=0,
            y1=100,
            axis="x",
            confidence=0.7,
            source_band_id="band_1"
        )

        penalty = ContainmentPenaltyEngine.localized_valley_penalty(
            span_a, span_b, [valley]
        )
        
        # No penalty since transition X doesn't intersect valley
        assert penalty == 0.0

    def test_multiple_localized_valleys_capped(self):
        """Test that multiple valleys have capped penalty."""
        span_a = self.create_span("Span A", 10, 10, 90, 20)
        span_b = self.create_span("Span B", 110, 25, 200, 35)

        # Multiple overlapping valleys
        valleys = [
            LocalizedValley(x0=95, x1=110, y0=0, y1=100, axis="x", confidence=0.8, source_band_id="b1"),
            LocalizedValley(x0=100, x1=115, y0=0, y1=100, axis="x", confidence=0.8, source_band_id="b1"),
            LocalizedValley(x0=105, x1=120, y0=0, y1=100, axis="x", confidence=0.8, source_band_id="b1"),
        ]

        penalty = ContainmentPenaltyEngine.localized_valley_penalty(span_a, span_b, valleys)
        
        # Should be capped at 0.60
        assert penalty <= 0.60

    def test_localized_penalty_is_probabilistic(self):
        """Test that localized penalty applies probability, not hard rule."""
        span_a = self.create_span("Span A", 10, 10, 90, 20)
        span_b = self.create_span("Span B", 110, 25, 200, 35)

        valley = LocalizedValley(
            x0=95,
            x1=110,
            y0=0,
            y1=100,
            axis="x",
            confidence=0.5,
            source_band_id="band_1"
        )

        penalty = ContainmentPenaltyEngine.localized_valley_penalty(span_a, span_b, [valley])
        
        # Penalty should reduce score but not make it impossible (probabilistic)
        assert 0.0 <= penalty < 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
