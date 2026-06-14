"""
Stage 1: Feature Extraction

Extracts comprehensive features from every block without making binary decisions.
Produces BlockFeatures for every block in the document.

Key principle: No early filtering. Every block is fully featured.
"""

from __future__ import annotations

import re
import logging
from statistics import mean, median
from typing import Optional

from backend.models import Document, Page, Block, Span
from backend.semantic.heading_detection.models import (
    BlockFeatures,
    TypographyFeatures,
    StructuralFeatures,
    PositionalFeatures,
    TextShapeFeatures,
    NeighborFeatures,
)

LOGGER = logging.getLogger(__name__)


class FeatureExtractor:
    """
    Extracts comprehensive features from document blocks.
    
    Operates in two passes:
    1. Compute document-wide statistics for normalization
    2. Extract features for each block with neighbor relationships
    """
    
    def __init__(self):
        # Regex patterns for text shape features
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        self.url_pattern = re.compile(r'https?://\S+|www\.\S+')
        self.phone_pattern = re.compile(r'\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b')
        self.date_pattern = re.compile(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|January|February|March|April|May|June|July|August|September|October|November|December|\d{1,2}/\d{1,2}/\d{2,4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})\b')
        self.bullet_pattern = re.compile(r'^[\s]*[-•*•◦▪]')
    
    def extract_all_blocks(self, document: Document) -> list[BlockFeatures]:
        """
        Extract features for all blocks in document.
        
        Returns:
            List of BlockFeatures, one per block (preserving order)
        """
        # Pass 1: Collect statistics for normalization
        doc_stats = self._compute_document_statistics(document)
        
        # Pass 2: Extract features with neighbor relationships
        all_blocks = []
        block_list = self._collect_all_blocks(document)
        
        for idx, block in enumerate(block_list):
            prev_block = block_list[idx - 1] if idx > 0 else None
            next_block = block_list[idx + 1] if idx < len(block_list) - 1 else None
            
            features = self._extract_block_features(
                block=block,
                prev_block=prev_block,
                next_block=next_block,
                doc_stats=doc_stats,
            )
            all_blocks.append(features)
        
        LOGGER.info(
            "Extracted features for %d blocks from %d pages",
            len(all_blocks),
            len(document.pages),
        )
        return all_blocks
    
    # ========================================================================
    # DOCUMENT-WIDE STATISTICS
    # ========================================================================
    
    def _compute_document_statistics(self, document: Document) -> dict[str, float]:
        """Compute statistics for normalization across document."""
        
        font_sizes = []
        gaps = []
        
        for page in document.pages:
            blocks = sorted(page.blocks, key=lambda b: (b.bbox.y0, b.bbox.x0))
            
            for idx, block in enumerate(blocks):
                # Collect font sizes from spans
                for line in block.lines:
                    for span in line.spans:
                        if span.font_size is not None:
                            font_sizes.append(span.font_size)
                
                # Collect gaps
                if idx < len(blocks) - 1:
                    next_block = blocks[idx + 1]
                    gap = next_block.bbox.y0 - block.bbox.y1
                    if gap > 0:
                        gaps.append(gap)
        
        return {
            "font_size_mean": mean(font_sizes) if font_sizes else 12.0,
            "font_size_max": max(font_sizes) if font_sizes else 24.0,
            "gap_mean": mean(gaps) if gaps else 6.0,
            "gap_max": max(gaps) if gaps else 30.0,
        }
    
    # ========================================================================
    # BLOCK COLLECTION
    # ========================================================================
    
    def _collect_all_blocks(self, document: Document) -> list[Block]:
        """Collect all blocks in reading order across all pages."""
        all_blocks = []
        for page in document.pages:
            # Sort by reading order: top-to-bottom, left-to-right
            sorted_blocks = sorted(page.blocks, key=lambda b: (b.bbox.y0, b.bbox.x0))
            all_blocks.extend(sorted_blocks)
        return all_blocks
    
    # ========================================================================
    # FEATURE EXTRACTION
    # ========================================================================
    
    def _extract_block_features(
        self,
        block: Block,
        prev_block: Optional[Block],
        next_block: Optional[Block],
        doc_stats: dict[str, float],
    ) -> BlockFeatures:
        """Extract complete feature set for a single block."""
        
        typography = self._extract_typography(block, doc_stats)
        structural = self._extract_structural(block)
        positional = self._extract_positional(block)
        text_shape = self._extract_text_shape(block.text)
        neighbor = self._extract_neighbor_features(block, prev_block, next_block)
        
        return BlockFeatures(
            block_id=block.block_id,
            text=block.text,
            page_index=0,  # Will be set properly
            typography=typography,
            structural=structural,
            positional=positional,
            text_shape=text_shape,
            neighbor=neighbor,
            doc_font_size_mean=doc_stats["font_size_mean"],
            doc_font_size_max=doc_stats["font_size_max"],
            doc_gap_mean=doc_stats["gap_mean"],
            doc_gap_max=doc_stats["gap_max"],
        )
    
    # ========================================================================
    # TYPOGRAPHY EXTRACTION
    # ========================================================================
    
    def _extract_typography(
        self,
        block: Block,
        doc_stats: dict[str, float],
    ) -> TypographyFeatures:
        """Extract font and styling features."""
        
        font_sizes = []
        is_bold = False
        is_italic = False
        font_families = set()
        colors = set()
        
        for line in block.lines:
            for span in line.spans:
                if span.font_size is not None:
                    font_sizes.append(span.font_size)
                
                if span.flags is not None:
                    # Flags: bit 0 = superscript, bit 1 = italic, bit 2 = serifed, bit 3 = monospaced
                    is_italic = is_italic or (span.flags & 0x02) != 0
                
                if span.font_name:
                    font_families.add(span.font_name.lower())
                    is_bold = is_bold or "bold" in span.font_name.lower()
                
                if span.color:
                    colors.add(span.color)
        
        font_size_mean = mean(font_sizes) if font_sizes else doc_stats["font_size_mean"]
        font_size_max = max(font_sizes) if font_sizes else doc_stats["font_size_max"]
        font_size_percentile = (font_size_mean / doc_stats["font_size_max"]) * 100
        
        text = block.text or ""
        upper_count = sum(1 for c in text if c.isupper())
        total_alpha = sum(1 for c in text if c.isalpha())
        caps_ratio = upper_count / total_alpha if total_alpha > 0 else 0.0
        
        return TypographyFeatures(
            font_size_mean=float(font_size_mean),
            font_size_max=float(font_size_max),
            font_size_percentile=float(font_size_percentile),
            is_bold=is_bold,
            is_italic=is_italic,
            font_family=list(font_families)[0] if font_families else None,
            font_family_change=False,  # Will be updated in neighbor features
            caps_ratio=float(caps_ratio),
            text_color=list(colors)[0] if colors else None,
            color_change=False,  # Will be updated in neighbor features
            letter_spacing_estimate=0.0,  # Would require more detailed span analysis
        )
    
    # ========================================================================
    # STRUCTURAL EXTRACTION
    # ========================================================================
    
    def _extract_structural(self, block: Block) -> StructuralFeatures:
        """Extract geometry and layout features."""
        
        block_height = block.bbox.height
        line_count = len(block.lines)
        
        # Count total spans
        span_count = sum(len(line.spans) for line in block.lines)
        
        # Average line height
        if block.lines:
            line_heights = [line.bbox.height for line in block.lines]
            avg_line_height = mean(line_heights) if line_heights else 0.0
        else:
            avg_line_height = 0.0
        
        return StructuralFeatures(
            gap_above=0.0,  # Set by neighbor features
            gap_below=0.0,  # Set by neighbor features
            block_height=float(block_height),
            line_count=line_count,
            span_count=span_count,
            avg_line_height=float(avg_line_height),
        )
    
    # ========================================================================
    # POSITIONAL EXTRACTION
    # ========================================================================
    
    def _extract_positional(self, block: Block) -> PositionalFeatures:
        """Extract location and alignment features."""
        
        x0 = block.bbox.x0
        x1 = block.bbox.x1
        y0 = block.bbox.y0
        y1 = block.bbox.y1
        
        # Estimate alignment based on x0 position
        # (0-0.2 = left, 0.35-0.65 = center, 0.8-1.0 = right)
        alignment = "left"
        if 0.35 <= x0 <= 0.65:
            alignment = "center"
        elif x0 > 0.8:
            alignment = "right"
        
        return PositionalFeatures(
            x0=float(x0),
            x1=float(x1),
            y0=float(y0),
            y1=float(y1),
            page_index=0,  # Should be set from block's page
            column_id=None,  # Could be detected from layout analysis
            alignment_bucket=alignment,
        )
    
    # ========================================================================
    # TEXT SHAPE EXTRACTION
    # ========================================================================
    
    def _extract_text_shape(self, text: str) -> TextShapeFeatures:
        """Extract pure text statistics (no semantic understanding)."""
        
        text = text or ""
        words = text.split()
        word_count = len(words)
        char_count = len(text)
        
        ends_with_colon = text.rstrip().endswith(":")
        
        contains_email = bool(self.email_pattern.search(text))
        contains_url = bool(self.url_pattern.search(text))
        contains_phone = bool(self.phone_pattern.search(text))
        
        contains_bullet = bool(self.bullet_pattern.match(text))
        contains_date = bool(self.date_pattern.search(text))
        
        # Punctuation ratio
        punctuation_count = sum(1 for c in text if c in ".,;:!?()[]{}\"'`-–—")
        punct_ratio = punctuation_count / len(text) if text else 0.0
        
        # Digit ratio
        digit_count = sum(1 for c in text if c.isdigit())
        digit_ratio = digit_count / len(text) if text else 0.0
        
        return TextShapeFeatures(
            word_count=word_count,
            character_count=char_count,
            ends_with_colon=ends_with_colon,
            contains_email=contains_email,
            contains_url=contains_url,
            contains_phone=contains_phone,
            contains_bullet=contains_bullet,
            contains_date_pattern=contains_date,
            punctuation_ratio=float(punct_ratio),
            digit_ratio=float(digit_ratio),
        )
    
    # ========================================================================
    # NEIGHBOR FEATURES
    # ========================================================================
    
    def _extract_neighbor_features(
        self,
        block: Block,
        prev_block: Optional[Block],
        next_block: Optional[Block],
    ) -> NeighborFeatures:
        """Extract characteristics of adjacent blocks."""
        
        # Compute gaps
        prev_gap = None
        if prev_block:
            gap = block.bbox.y0 - prev_block.bbox.y1
            if gap > 0:
                prev_gap = gap
        
        next_gap = None
        if next_block:
            gap = next_block.bbox.y0 - block.bbox.y1
            if gap > 0:
                next_gap = gap
        
        # Previous block typography
        prev_font_size = None
        prev_bold = None
        prev_alignment = None
        if prev_block:
            prev_fonts = []
            for line in prev_block.lines:
                for span in line.spans:
                    if span.font_size:
                        prev_fonts.append(span.font_size)
            prev_font_size = mean(prev_fonts) if prev_fonts else None
            
            prev_bold = any(
                "bold" in (span.font_name or "").lower()
                for line in prev_block.lines
                for span in line.spans
            )
            
            prev_alignment = "left"  # Would compute from prev_block.bbox.x0
        
        # Next block typography
        next_font_size = None
        next_bold = None
        next_alignment = None
        if next_block:
            next_fonts = []
            for line in next_block.lines:
                for span in line.spans:
                    if span.font_size:
                        next_fonts.append(span.font_size)
            next_font_size = mean(next_fonts) if next_fonts else None
            
            next_bold = any(
                "bold" in (span.font_name or "").lower()
                for line in next_block.lines
                for span in line.spans
            )
            
            next_alignment = "left"  # Would compute from next_block.bbox.x0
        
        return NeighborFeatures(
            previous_gap=prev_gap,
            next_gap=next_gap,
            previous_font_size=prev_font_size,
            next_font_size=next_font_size,
            previous_bold=prev_bold,
            next_bold=next_bold,
            previous_alignment=prev_alignment,
            next_alignment=next_alignment,
        )
