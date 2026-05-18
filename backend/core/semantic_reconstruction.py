"""Minimal semantic ISR reconstruction - strict locality constraints only."""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from backend.models import Block, BoundingBox, CandidateHeading, Document, Page
from backend.semantic import SemanticAnchor, SemanticBlock, SemanticDocument, SemanticSection
from backend.core.pipeline import PipelineContext
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)

# Locality constraints (in points)
MAX_HEADING_CLAIM_DISTANCE = 150.0  # Max vertical distance from heading to claimed block
MAX_SECTION_SPAN = 400.0  # Max vertical span of a section before forcing boundary
MIN_SPACING_DISCONTINUITY = 40.0  # Spacing gap that triggers boundary


@dataclass
class LocalityBoundedSection:
    """Internal structure for building semantic sections with locality."""
    heading: Optional[CandidateHeading]
    heading_block_index: Optional[int]
    blocks: list[Block]
    block_pages: list[int]  # Page index for each block
    page_indices: set[int]
    start_y: float
    end_y: float


def build_semantic_document(document: Document) -> SemanticDocument:
    """Build minimal SemanticDocument with strict locality constraints.
    
    Key principles:
    - Headings anchor only nearby content (within MAX_HEADING_CLAIM_DISTANCE)
    - Sections terminate at large spacing gaps
    - Multi-page sections are conservative (terminate at page breaks)
    - Physical locality dominates over semantic similarity
    """
    semantic_doc = SemanticDocument(
        document_id=document.document_id,
        pages=[],
        sections=[],
        metadata={
            "reconstruction_mode": "locality_bounded",
            "max_heading_claim_distance": MAX_HEADING_CLAIM_DISTANCE,
            "max_section_span": MAX_SECTION_SPAN,
            "min_spacing_discontinuity": MIN_SPACING_DISCONTINUITY,
        }
    )
    
    if not document.pages:
        return semantic_doc
    
    # Store page metadata
    semantic_doc.pages = [
        {
            "index": p.page_index,
            "width": p.width,
            "height": p.height,
            "block_count": len(p.blocks)
        }
        for p in document.pages
    ]
    
    # Build block lookup for easy access
    all_blocks_by_page = {}
    for page in document.pages:
        all_blocks_by_page[page.page_index] = page.blocks
    
    # Extract candidate headings
    headings_by_page = {}
    if document.candidate_headings:
        for heading in document.candidate_headings:
            if heading.page_index not in headings_by_page:
                headings_by_page[heading.page_index] = []
            headings_by_page[heading.page_index].append(heading)
    
    # Build sections with strict locality constraints
    semantic_sections = _reconstruct_sections_with_locality(
        document.pages,
        all_blocks_by_page,
        headings_by_page,
    )
    
    # Convert to SemanticSection objects
    for idx, section in enumerate(semantic_sections):
        semantic_section = SemanticSection(
            section_id=f"section_{idx}",
            label=section.heading.text if section.heading else f"Unlabeled-{idx}",
            blocks=[],
            anchor=None,
            metadata={
                "start_y": section.start_y,
                "end_y": section.end_y,
                "pages": list(section.page_indices),
                "locality_bounded": True,
            }
        )
        
        # Add anchor if heading exists
        if section.heading and section.heading_block_index is not None:
            heading_block = section.blocks[section.heading_block_index]
            semantic_section.anchor = SemanticAnchor(
                block_id=heading_block.block_id,
                page=section.heading.page_index,
                bbox=section.heading.bbox,
                text=section.heading.text,
            )
        
        # Add blocks to section
        for block_idx, block in enumerate(section.blocks):
            page_idx = section.block_pages[block_idx] if block_idx < len(section.block_pages) else list(section.page_indices)[0]
            semantic_block = SemanticBlock(
                block_id=block.block_id,
                text=block.text or "",
                bbox=block.normalized_bbox or block.bbox,
                page=page_idx,
                block_type=_classify_block_type(block, is_heading=(block_idx == section.heading_block_index)),
                metadata={
                    "order_in_section": block_idx,
                    "original_y": block.bbox.y0,
                }
            )
            semantic_section.blocks.append(semantic_block)
        
        semantic_doc.sections.append(semantic_section)
    
    return semantic_doc


def _reconstruct_sections_with_locality(
    pages: list[Page],
    all_blocks_by_page: dict[int, list[Block]],
    headings_by_page: dict[int, list[CandidateHeading]],
) -> list[LocalityBoundedSection]:
    """Reconstruct sections with strict locality constraints.
    
    Algorithm:
    1. For each page in order
    2. For each block in reading order (y-sorted)
    3. Find nearby headings that claim this block
    4. Group blocks until hitting boundary condition
    5. Terminate section at spacing gap or page break
    """
    sections = []
    
    for page in pages:
        page_blocks = all_blocks_by_page.get(page.page_index, [])
        page_headings = headings_by_page.get(page.page_index, [])
        
        if not page_blocks:
            continue
        
        # Sort blocks by reading order (y-first, then x)
        sorted_blocks = sorted(
            page_blocks,
            key=lambda b: (b.bbox.y0, b.bbox.x0)
        )
        
        # Group blocks into sections
        current_section = None
        prev_block_y1 = None
        
        for block_idx, block in enumerate(sorted_blocks):
            # Check if this block should start a new section (heading)
            nearby_heading = _find_nearby_heading(
                block, page_headings, max_distance=15.0  # Tight threshold for heading match
            )
            
            # Check boundary conditions
            should_terminate = False
            
            # Boundary: large spacing gap
            if prev_block_y1 is not None:
                spacing = block.bbox.y0 - prev_block_y1
                if spacing > MIN_SPACING_DISCONTINUITY:
                    should_terminate = True
            
            # Boundary: section span too large (check BEFORE adding block)
            if current_section:
                # What would the span be if we add this block?
                potential_end_y = block.bbox.y1
                potential_span = potential_end_y - current_section.start_y
                if potential_span > MAX_SECTION_SPAN:
                    should_terminate = True
            
            # Boundary: new heading appears
            if nearby_heading and current_section is not None:
                should_terminate = True
            
            # Start or continue section
            if should_terminate and current_section is not None:
                sections.append(current_section)
                current_section = None
            
            if current_section is None:
                # Start new section
                current_section = LocalityBoundedSection(
                    heading=nearby_heading,
                    heading_block_index=0 if nearby_heading else None,
                    blocks=[block],
                    block_pages=[page.page_index],
                    page_indices={page.page_index},
                    start_y=block.bbox.y0,
                    end_y=block.bbox.y1,
                )
            else:
                # Add block to current section (if within claim distance from heading)
                if current_section.heading:
                    distance_from_heading = block.bbox.y0 - current_section.heading.bbox.y1
                    if distance_from_heading <= MAX_HEADING_CLAIM_DISTANCE:
                        current_section.blocks.append(block)
                        current_section.block_pages.append(page.page_index)
                        current_section.end_y = block.bbox.y1
                        current_section.page_indices.add(page.page_index)
                    else:
                        # Too far from heading, start new section
                        sections.append(current_section)
                        current_section = LocalityBoundedSection(
                            heading=None,
                            heading_block_index=None,
                            blocks=[block],
                            block_pages=[page.page_index],
                            page_indices={page.page_index},
                            start_y=block.bbox.y0,
                            end_y=block.bbox.y1,
                        )
                else:
                    # No heading yet, just add block
                    current_section.blocks.append(block)
                    current_section.block_pages.append(page.page_index)
                    current_section.end_y = block.bbox.y1
                    current_section.page_indices.add(page.page_index)
            
            prev_block_y1 = block.bbox.y1
        
        # Finalize last section
        if current_section is not None:
            sections.append(current_section)
    
    return sections


def _find_nearby_heading(
    block: Block,
    headings: list[CandidateHeading],
    max_distance: float = 15.0
) -> Optional[CandidateHeading]:
    """Find heading that matches this block (very strict locality)."""
    for heading in headings:
        # Must be same block (matching bbox within tolerance)
        x_match = abs(block.bbox.x0 - heading.bbox.x0) < 5.0
        y_match = abs(block.bbox.y0 - heading.bbox.y0) < 5.0
        text_match = heading.text.lower() in block.text.lower()
        
        if x_match and y_match and text_match:
            return heading
    
    return None


def _classify_block_type(block: Block, is_heading: bool = False) -> str:
    """Classify block type (deterministic, local)."""
    if is_heading:
        return "heading"
    
    text = (block.text or "").strip()
    if not text:
        return "empty"
    
    # Simple heuristics
    if text.startswith("•") or text.startswith("-") or text.startswith("*"):
        return "list_item"
    
    if len(text) < 50:
        return "short_text"
    
    return "paragraph"


__all__ = ["build_semantic_document", "MAX_HEADING_CLAIM_DISTANCE", "MAX_SECTION_SPAN"]
