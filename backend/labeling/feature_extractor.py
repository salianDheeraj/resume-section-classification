from __future__ import annotations

import re
import statistics
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from backend.models import Block, Page

# Regular expressions for date detection
DATE_PATTERN = re.compile(
    r"\b(19\d{2}|20\d{2})\b"  # 4 digit year
    r"|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b"  # Months
    r"|\b(Present|Current|Till Date|till date)\b",
    re.IGNORECASE
)

# Common bullet characters/patterns
BULLET_CHARS = ("•", "–", "-", "—", "▪", "", "o", "x", "■", "✔", "*", "•", "·", "•", "§")
NUMBER_BULLET_PATTERN = re.compile(r"^\d+[\.\)]\s")

class BlockFeatureVector(BaseModel):
    # Metadata
    block_id: str
    resume_id: str
    page_index: int
    block_index: int
    text: str

    # Typography features
    font_size: float
    font_size_percentile: float
    is_bold: int
    is_italic: int
    caps_ratio: float

    # Text shape features
    word_count: int
    line_count: int
    char_count: int
    contains_colon: int
    contains_date: int
    contains_bullet: int

    # Geometry features
    x0: float
    y0: float
    width: float
    height: float
    gap_above: float
    gap_below: float

    # Neighbor features
    prev_font_size: float
    prev_word_count: int
    prev_block_has_bullet: int
    next_font_size: float
    next_word_count: int
    next_line_count: int
    next_gap: float
    next_block_has_bullet: int

    # Transition features
    font_size_change: float
    indent_change: float
    alignment_change: int


def get_block_median_font_size(block: Block) -> float:
    sizes = [
        span.font_size 
        for line in block.lines 
        for span in line.spans 
        if span.font_size is not None
    ]
    if sizes:
        return float(statistics.median(sizes))
    return 10.0  # fallback


def check_is_bold(block: Block) -> int:
    for line in block.lines:
        for span in line.spans:
            font_name = (span.font_name or "").lower()
            if any(term in font_name for term in ("bold", "semibold", "black", "heavy", "medium")):
                return 1
    return 0


def check_is_italic(block: Block) -> int:
    for line in block.lines:
        for span in line.spans:
            font_name = (span.font_name or "").lower()
            if any(term in font_name for term in ("italic", "oblique")):
                return 1
    return 0


def get_caps_ratio(text: str) -> float:
    alpha_chars = [c for c in text if c.isalpha()]
    if not alpha_chars:
        return 0.0
    caps_chars = [c for c in alpha_chars if c.isupper()]
    return len(caps_chars) / len(alpha_chars)


def check_has_bullet(text: str) -> int:
    trimmed = text.strip()
    if not trimmed:
        return 0
    if trimmed.startswith(BULLET_CHARS):
        return 1
    if NUMBER_BULLET_PATTERN.match(trimmed):
        return 1
    return 0


def extract_block_features(
    blocks: List[Block], 
    block_index: int, 
    page_index: int, 
    resume_id: str
) -> BlockFeatureVector:
    """Extract features for the block at block_index in the list of page blocks."""
    block = blocks[block_index]
    text = (block.text or "").strip()
    
    # 1. Typography
    font_size = get_block_median_font_size(block)
    
    # Calculate font size percentile rank on the page
    all_sizes = sorted([get_block_median_font_size(b) for b in blocks])
    if len(all_sizes) > 1:
        rank = all_sizes.index(font_size)
        font_size_percentile = rank / (len(all_sizes) - 1)
    else:
        font_size_percentile = 0.5

    is_bold = check_is_bold(block)
    is_italic = check_is_italic(block)
    caps_ratio = get_caps_ratio(text)

    # 2. Text shape
    word_count = len(text.split())
    line_count = len(block.lines)
    char_count = len(text)
    contains_colon = 1 if text.endswith(":") else 0
    contains_date = 1 if DATE_PATTERN.search(text) else 0
    contains_bullet = check_has_bullet(text)

    # 3. Geometry
    x0 = block.bbox.x0
    y0 = block.bbox.y0
    width = block.bbox.width
    height = block.bbox.height

    # Spacing/gaps relative to page layout
    gap_above = 0.0
    if block_index > 0:
        prev_block = blocks[block_index - 1]
        gap_above = max(0.0, y0 - prev_block.bbox.y1)

    gap_below = 0.0
    if block_index < len(blocks) - 1:
        next_block = blocks[block_index + 1]
        gap_below = max(0.0, next_block.bbox.y0 - block.bbox.y1)

    # 4. Neighbors
    # Previous block features
    if block_index > 0:
        prev_block = blocks[block_index - 1]
        prev_font_size = get_block_median_font_size(prev_block)
        prev_word_count = len((prev_block.text or "").split())
        prev_block_has_bullet = check_has_bullet(prev_block.text or "")
        prev_x0 = prev_block.bbox.x0
    else:
        prev_font_size = font_size
        prev_word_count = 0
        prev_block_has_bullet = 0
        prev_x0 = x0

    # Next block features
    if block_index < len(blocks) - 1:
        next_block = blocks[block_index + 1]
        next_font_size = get_block_median_font_size(next_block)
        next_word_count = len((next_block.text or "").split())
        next_line_count = len(next_block.lines)
        next_block_has_bullet = check_has_bullet(next_block.text or "")
        
        # next gap is space between next block and block after it
        next_gap = 0.0
        if block_index < len(blocks) - 2:
            after_next = blocks[block_index + 2]
            next_gap = max(0.0, after_next.bbox.y0 - next_block.bbox.y1)
    else:
        next_font_size = font_size
        next_word_count = 0
        next_line_count = 0
        next_block_has_bullet = 0
        next_gap = 0.0

    # 5. Transitions
    font_size_change = font_size - prev_font_size
    indent_change = x0 - prev_x0
    
    # Rough check for center alignment change vs previous block
    # alignment is center if horizontal margins are balanced, but for transition feature we check if centers align
    block_center = x0 + width / 2.0
    if block_index > 0:
        prev_block = blocks[block_index - 1]
        prev_center = prev_block.bbox.x0 + prev_block.bbox.width / 2.0
        alignment_change = 1 if abs(block_center - prev_center) > 15.0 else 0
    else:
        alignment_change = 0

    return BlockFeatureVector(
        block_id=block.block_id,
        resume_id=resume_id,
        page_index=page_index,
        block_index=block_index,
        text=text,
        font_size=font_size,
        font_size_percentile=font_size_percentile,
        is_bold=is_bold,
        is_italic=is_italic,
        caps_ratio=caps_ratio,
        word_count=word_count,
        line_count=line_count,
        char_count=char_count,
        contains_colon=contains_colon,
        contains_date=contains_date,
        contains_bullet=contains_bullet,
        x0=x0,
        y0=y0,
        width=width,
        height=height,
        gap_above=gap_above,
        gap_below=gap_below,
        prev_font_size=prev_font_size,
        prev_word_count=prev_word_count,
        prev_block_has_bullet=prev_block_has_bullet,
        next_font_size=next_font_size,
        next_word_count=next_word_count,
        next_line_count=next_line_count,
        next_gap=next_gap,
        next_block_has_bullet=next_block_has_bullet,
        font_size_change=font_size_change,
        indent_change=indent_change,
        alignment_change=alignment_change
    )
