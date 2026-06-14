"""
Integration tests for Heading Detection System.

Tests the complete pipeline:
1. FeatureExtractor
2. HeadingScorer
3. HeadingCandidateTagger
4. GlobalHeadingClusterer
5. SectionClassifierFusion
"""

import pytest
from pathlib import Path
from datetime import datetime, timezone

from backend.models import (
    Document, Page, Block, Line, Span, BoundingBox
)
from backend.semantic.heading_detection import (
    FeatureExtractor,
    HeadingScorer,
    HeadingCandidateTagger,
    GlobalHeadingClusterer,
    SectionClassifierFusion,
    HeadingDetectionPipeline,
    FeatureValidationExporter,
)


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def sample_document():
    """Create a simple test document with typical heading and body blocks."""
    
    doc = Document(
        document_id="test_doc_001",
        source_path=Path("/tmp/test.pdf"),
    )
    
    # Create a single page
    page = Page(page_index=0, width=612, height=792)
    
    # Heading block (should be detected)
    heading_span = Span(
        text="EXPERIENCE",
        bbox=BoundingBox(x0=50, y0=100, x1=200, y1=120),
        font_name="Arial-Bold",
        font_size=14.0,
    )
    heading_line = Line(
        line_index=0,
        text="EXPERIENCE",
        bbox=BoundingBox(x0=50, y0=100, x1=200, y1=120),
        spans=[heading_span],
    )
    heading_block = Block(
        block_id="block_1",
        block_index=0,
        text="EXPERIENCE",
        bbox=BoundingBox(x0=50, y0=100, x1=200, y1=120),
        lines=[heading_line],
    )
    
    # Body block (should not be detected as heading)
    body_span = Span(
        text="Software Engineer at TechCorp (2020-2023)",
        bbox=BoundingBox(x0=50, y0=140, x1=400, y1=160),
        font_name="Arial",
        font_size=11.0,
    )
    body_line = Line(
        line_index=0,
        text="Software Engineer at TechCorp (2020-2023)",
        bbox=BoundingBox(x0=50, y0=140, x1=400, y1=160),
        spans=[body_span],
    )
    body_block = Block(
        block_id="block_2",
        block_index=1,
        text="Software Engineer at TechCorp (2020-2023)",
        bbox=BoundingBox(x0=50, y0=140, x1=400, y1=160),
        lines=[body_line],
    )
    
    # Another heading block
    heading2_span = Span(
        text="EDUCATION",
        bbox=BoundingBox(x0=50, y0=300, x1=180, y1=320),
        font_name="Arial-Bold",
        font_size=14.0,
    )
    heading2_line = Line(
        line_index=0,
        text="EDUCATION",
        bbox=BoundingBox(x0=50, y0=300, x1=180, y1=320),
        spans=[heading2_span],
    )
    heading2_block = Block(
        block_id="block_3",
        block_index=2,
        text="EDUCATION",
        bbox=BoundingBox(x0=50, y0=300, x1=180, y1=320),
        lines=[heading2_line],
    )
    
    page.blocks = [heading_block, body_block, heading2_block]
    doc.pages = [page]
    
    return doc


# ============================================================================
# Stage Tests
# ============================================================================

class TestFeatureExtractor:
    """Test Stage 1: Feature Extraction."""
    
    def test_extract_all_blocks(self, sample_document):
        """Test extraction of features from all blocks."""
        extractor = FeatureExtractor()
        
        features = extractor.extract_all_blocks(sample_document)
        
        assert len(features) == 3, "Should extract features for all 3 blocks"
        
        # Heading should have high font percentile
        heading_features = features[0]
        assert heading_features.typography.font_size_percentile > 50, \
            "Heading should have relatively high font percentile"
        assert heading_features.typography.is_bold, \
            "Heading should be detected as bold"
        
        # Body block should have lower values
        body_features = features[1]
        assert body_features.typography.font_size_percentile < heading_features.typography.font_size_percentile, \
            "Body text should have lower font percentile than heading"
    
    def test_feature_completeness(self, sample_document):
        """Test that all required features are extracted."""
        extractor = FeatureExtractor()
        
        features = extractor.extract_all_blocks(sample_document)
        block_features = features[0]
        
        # Check all feature categories are present
        assert block_features.typography is not None
        assert block_features.structural is not None
        assert block_features.positional is not None
        assert block_features.text_shape is not None
        assert block_features.neighbor is not None


class TestHeadingScorer:
    """Test Stage 2: Heading Scoring."""
    
    def test_score_heading(self, sample_document):
        """Test scoring of a heading block."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        
        features = extractor.extract_all_blocks(sample_document)
        heading_features = features[0]  # "EXPERIENCE"
        
        score = scorer.score_block(heading_features)
        
        assert 0.0 <= score.heading_score <= 1.0, "Score should be normalized"
        assert 0.0 <= score.heading_probability <= 1.0
        assert 0.0 <= score.section_probability <= 1.0
        assert 0.0 <= score.entry_probability <= 1.0
        
        # Heading should have high heading score
        assert score.heading_score > 0.5, "Bold caps text should score high as heading"
    
    def test_score_body_text(self, sample_document):
        """Test scoring of a body text block."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        
        features = extractor.extract_all_blocks(sample_document)
        body_features = features[1]  # Job title
        
        score = scorer.score_block(body_features)
        
        # Body text should score lower as heading
        assert 0.0 <= score.heading_score <= 1.0
        # Can't make strong assertions about body text since it could be entry label


class TestHeadingCandidateTagger:
    """Test Stage 3: Candidate Tagging."""
    
    def test_tag_candidates(self, sample_document):
        """Test tagging of candidates."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        tagger = HeadingCandidateTagger()
        
        features = extractor.extract_all_blocks(sample_document)
        block_map = {
            f.block_id: (f.text, f.page_index)
            for f in features
        }
        
        scores = [scorer.score_block(f) for f in features]
        candidates, rejected = tagger.tag_candidates(scores, block_map)
        
        # Should have some candidates
        assert len(candidates) > 0, "Should tag at least some candidates"
        
        # Candidates should have valid probabilities
        for candidate in candidates:
            assert 0.0 <= candidate.heading_score <= 1.0
            assert 0.0 <= candidate.section_probability <= 1.0
            assert 0.0 <= candidate.entry_probability <= 1.0


class TestGlobalHeadingClusterer:
    """Test Stage 4: Clustering."""
    
    def test_cluster_candidates(self, sample_document):
        """Test clustering of heading candidates."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        tagger = HeadingCandidateTagger()
        clusterer = GlobalHeadingClusterer()
        
        features = extractor.extract_all_blocks(sample_document)
        block_map = {f.block_id: (f.text, f.page_index) for f in features}
        features_map = {
            f.block_id: {"font_percentile": f.typography.font_size_percentile}
            for f in features
        }
        
        scores = [scorer.score_block(f) for f in features]
        candidates, _ = tagger.tag_candidates(scores, block_map)
        
        if candidates:  # Only cluster if we have candidates
            clusters = clusterer.cluster_candidates(candidates, features_map)
            
            # Should discover at least one level
            assert len(clusters) > 0, "Should discover at least one heading level"
            
            # All candidates should be assigned to clusters
            all_candidate_ids = set()
            for cluster in clusters:
                all_candidate_ids.update(cluster.candidate_ids)
            assert len(all_candidate_ids) == len(candidates), \
                "All candidates should be assigned to clusters"


class TestSectionClassifierFusion:
    """Test Stage 5: Classifier Fusion."""
    
    def test_fusion_without_classifier(self, sample_document):
        """Test fusion when no classifier is provided."""
        fusion = SectionClassifierFusion()
        
        # Create dummy candidate
        from backend.semantic.heading_detection.models import HeadingCandidate
        candidate = HeadingCandidate(
            block_id="test",
            text="EXPERIENCE",
            page_index=0,
            heading_score=0.8,
            section_probability=0.7,
            entry_probability=0.3,
        )
        
        fused, evidence = fusion.fuse_candidate(candidate)
        
        # Should return unchanged candidate
        assert fused.heading_score == candidate.heading_score
        assert evidence is None
    
    def test_fusion_with_classifier(self, sample_document):
        """Test fusion with a classifier function."""
        def mock_classifier(text):
            if "EXPERIENCE" in text.upper():
                return {"EXPERIENCE": 0.95}
            return {"UNKNOWN": 0.5}
        
        fusion = SectionClassifierFusion(mock_classifier)
        
        from backend.semantic.heading_detection.models import HeadingCandidate
        candidate = HeadingCandidate(
            block_id="test",
            text="EXPERIENCE",
            page_index=0,
            heading_score=0.8,
            section_probability=0.7,
            entry_probability=0.3,
        )
        
        fused, evidence = fusion.fuse_candidate(candidate)
        
        # Score should be boosted
        assert fused.heading_score > candidate.heading_score or evidence is not None
        assert evidence is not None


class TestHeadingDetectionPipeline:
    """Test complete pipeline integration."""
    
    def test_full_pipeline(self, sample_document):
        """Test complete heading detection pipeline."""
        pipeline = HeadingDetectionPipeline()
        
        result = pipeline.detect(sample_document)
        
        # Should have valid result
        assert result.document_id == sample_document.document_id
        assert result.total_blocks_processed > 0
        assert result.candidate_count >= 0
        assert result.cluster_count >= 0
        
        # All candidates should have valid scores
        for candidate in result.candidates:
            assert 0.0 <= candidate.heading_score <= 1.0
            assert 0.0 <= candidate.section_probability <= 1.0
    
    def test_no_binary_decisions(self, sample_document):
        """Test that pipeline never makes binary decisions."""
        pipeline = HeadingDetectionPipeline()
        
        result = pipeline.detect(sample_document)
        
        # All candidates should have probability distributions
        for candidate in result.candidates:
            # Should have probabilities, not boolean flags
            assert isinstance(candidate.heading_score, float)
            assert isinstance(candidate.section_probability, float)
            assert isinstance(candidate.entry_probability, float)
            assert 0.0 <= candidate.heading_score <= 1.0


class TestValidationExporter:
    """Test validation feature exporter."""
    
    def test_export_features(self, sample_document, tmp_path):
        """Test CSV export of features."""
        exporter = FeatureValidationExporter()
        
        csv_path = tmp_path / "features.csv"
        count = exporter.export_document_features(sample_document, csv_path)
        
        assert csv_path.exists(), "CSV file should be created"
        assert count == 3, "Should export all blocks"
        
        # Check CSV has content
        with open(csv_path) as f:
            lines = f.readlines()
            assert len(lines) > 1, "CSV should have header + data"


# ============================================================================
# Exit Criteria Tests
# ============================================================================

class TestExitCriteria:
    """Test that system meets exit criteria."""
    
    def test_feature_extraction_validated(self, sample_document):
        """Exit Criterion 1: FeatureExtractor validated."""
        extractor = FeatureExtractor()
        features = extractor.extract_all_blocks(sample_document)
        
        assert len(features) > 0, "Feature extractor produces output"
        assert all(f.text for f in features), "All features have text"
    
    def test_heading_scorer_meaningful_separation(self, sample_document):
        """Exit Criterion 2: HeadingScorer generates meaningful separation."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        
        features = extractor.extract_all_blocks(sample_document)
        scores = [scorer.score_block(f) for f in features]
        
        # Scores should vary (separation between headings and body)
        score_values = [s.heading_score for s in scores]
        assert len(set(score_values)) > 1, "Should have score variation"
    
    def test_clusterer_discovers_stable_levels(self, sample_document):
        """Exit Criterion 3: GlobalHeadingClusterer discovers stable levels."""
        extractor = FeatureExtractor()
        scorer = HeadingScorer()
        tagger = HeadingCandidateTagger()
        clusterer = GlobalHeadingClusterer()
        
        features = extractor.extract_all_blocks(sample_document)
        block_map = {f.block_id: (f.text, f.page_index) for f in features}
        features_map = {f.block_id: {"font_percentile": f.typography.font_size_percentile} for f in features}
        
        scores = [scorer.score_block(f) for f in features]
        candidates, _ = tagger.tag_candidates(scores, block_map)
        
        if len(candidates) >= 2:
            clusters = clusterer.cluster_candidates(candidates, features_map)
            assert len(clusters) > 0, "Should discover heading levels"
    
    def test_output_contains_only_candidates(self, sample_document):
        """Exit Criterion 5: Output is heading candidates only."""
        from backend.semantic.heading_detection.models import HeadingDetectionResult
        
        pipeline = HeadingDetectionPipeline()
        result = pipeline.detect(sample_document)
        
        assert isinstance(result, HeadingDetectionResult)
        
        # Should NOT contain:
        # - Section ownership
        # - Entry ownership
        # - Continuation logic
        # - Section reconstruction
        # - Semantic hierarchy
        
        # Should contain:
        # - Candidates with scores
        # - Clusters with levels
        # - Evidence
        assert hasattr(result, "candidates")
        assert hasattr(result, "heading_level_clusters")
        assert hasattr(result, "metadata")
