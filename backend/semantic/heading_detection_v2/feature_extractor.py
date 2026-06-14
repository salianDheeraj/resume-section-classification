from __future__ import annotations

import re
import string
from dataclasses import dataclass
from statistics import mean

from backend.models import Block, Document, Page


@dataclass(frozen=True, slots=True)
class BlockFeatures:
    document_id: str
    source_path: str
    block_id: str
    page_index: int
    block_index: int
    text: str

    font_size: float | None
    font_size_min: float | None
    font_size_max: float | None
    font_size_range: float | None
    font_size_percentile: float | None
    font_family_count: int
    is_bold: bool
    is_italic: bool
    caps_ratio: float

    word_count: int
    line_count: int
    character_count: int
    avg_word_length: float
    punctuation_ratio: float
    digit_ratio: float
    ends_with_colon: bool
    starts_with_bullet: bool

    bbox_x0: float
    bbox_y0: float
    bbox_x1: float
    bbox_y1: float
    bbox_width: float
    bbox_height: float
    bbox_area: float
    page_width: float | None
    page_height: float | None
    x0_ratio: float | None
    y0_ratio: float | None
    width_ratio: float | None
    height_ratio: float | None
    gap_above: float | None

    gap_above_percentile: float | None
    gap_below: float | None
    gap_below_percentile: float | None
    alignment: str
    span_count: int
    avg_line_height: float

    prev_font_size: float | None
    prev_is_bold: bool | None
    prev_word_count: int | None
    prev_line_count: int | None
    next_font_size: float | None
    next_is_bold: bool | None
    next_word_count: int | None
    next_line_count: int | None
    prev_gap_above: float | None


@dataclass(frozen=True, slots=True)
class _BlockTypography:
    font_size: float | None
    font_size_min: float | None
    font_size_max: float | None
    font_family_count: int
    is_bold: bool
    is_italic: bool


class FeatureExtractor:
    """Extract observable block features without assigning heading likelihood."""

    BULLET_PATTERN = re.compile(r"^\s*[\u2022\u25e6\u25aa\u25cf\u2043\-*]")

    def __init__(self, document: Document):
        self.document = document
        self._typography = {
            block.block_id: self._extract_typography(block)
            for page in document.pages
            for block in page.blocks
        }
        self._font_sizes = sorted(
            typography.font_size
            for typography in self._typography.values()
            if typography.font_size is not None
        )
        self._positive_gaps = sorted(
            gap
            for page in document.pages
            for gap in self._page_gaps(page)
            if gap > 0
        )

    def extract_all_features(self) -> list[BlockFeatures]:
        features: list[BlockFeatures] = []
        for page in self.document.pages:
            for block_index, block in enumerate(page.blocks):
                previous = page.blocks[block_index - 1] if block_index > 0 else None
                following = page.blocks[block_index + 1] if block_index + 1 < len(page.blocks) else None
                previous_previous = page.blocks[block_index - 2] if block_index > 1 else None
                features.append(
                    self._extract_block_features(
                        page,
                        block,
                        block_index,
                        previous,
                        following,
                        previous_previous,
                    )
                )
        return features

    def _extract_block_features(
        self,
        page: Page,
        block: Block,
        block_index: int,
        previous: Block | None,
        following: Block | None,
        previous_previous: Block | None,
    ) -> BlockFeatures:
        text = block.text or ""
        words = text.split()
        typography = self._typography[block.block_id]
        previous_typography = self._typography.get(previous.block_id) if previous else None
        next_typography = self._typography.get(following.block_id) if following else None
        gap_above = self._gap_between(previous, block)
        gap_below = self._gap_between(block, following)
        page_width = page.width or (page.raw_bbox.width if page.raw_bbox else None)
        page_height = page.height or (page.raw_bbox.height if page.raw_bbox else None)

        return BlockFeatures(
            document_id=self.document.document_id,
            source_path=str(self.document.source_path),
            block_id=block.block_id,
            page_index=page.page_index,
            block_index=block_index,
            text=text,
            font_size=typography.font_size,
            font_size_min=typography.font_size_min,
            font_size_max=typography.font_size_max,
            font_size_range=(
                typography.font_size_max - typography.font_size_min
                if typography.font_size_max is not None and typography.font_size_min is not None
                else None
            ),
            font_size_percentile=self._percentile_rank(typography.font_size, self._font_sizes),
            font_family_count=typography.font_family_count,
            is_bold=typography.is_bold,
            is_italic=typography.is_italic,
            caps_ratio=self._caps_ratio(text),
            word_count=len(words),
            line_count=len(block.lines),
            character_count=len(text),
            avg_word_length=mean(len(word) for word in words) if words else 0.0,
            punctuation_ratio=self._character_ratio(text, string.punctuation),
            digit_ratio=sum(character.isdigit() for character in text) / len(text) if text else 0.0,
            ends_with_colon=text.rstrip().endswith(":"),
            starts_with_bullet=bool(self.BULLET_PATTERN.match(text)),
            bbox_x0=block.bbox.x0,
            bbox_y0=block.bbox.y0,
            bbox_x1=block.bbox.x1,
            bbox_y1=block.bbox.y1,
            bbox_width=block.bbox.width,
            bbox_height=block.bbox.height,
            bbox_area=block.bbox.width * block.bbox.height,
            page_width=page_width,
            page_height=page_height,
            x0_ratio=block.bbox.x0 / page_width if page_width else None,
            y0_ratio=block.bbox.y0 / page_height if page_height else None,
            width_ratio=block.bbox.width / page_width if page_width else None,
            height_ratio=block.bbox.height / page_height if page_height else None,
            gap_above=gap_above,
            gap_above_percentile=self._percentile_rank(gap_above, self._positive_gaps),
            gap_below=gap_below,
            gap_below_percentile=self._percentile_rank(gap_below, self._positive_gaps),
            alignment=self._alignment(block, page),
            span_count=sum(len(line.spans) for line in block.lines),
            avg_line_height=mean(line.bbox.height for line in block.lines) if block.lines else 0.0,
            prev_font_size=previous_typography.font_size if previous_typography else None,
            prev_is_bold=previous_typography.is_bold if previous_typography else None,
            prev_word_count=len((previous.text or "").split()) if previous else None,
            prev_line_count=len(previous.lines) if previous else None,
            next_font_size=next_typography.font_size if next_typography else None,
            next_is_bold=next_typography.is_bold if next_typography else None,
            next_word_count=len((following.text or "").split()) if following else None,
            next_line_count=len(following.lines) if following else None,
            prev_gap_above=self._gap_between(previous_previous, previous),
        )

    @staticmethod
    def _extract_typography(block: Block) -> _BlockTypography:
        spans = [span for line in block.lines for span in line.spans]
        font_sizes = [span.font_size for span in spans if span.font_size is not None]
        font_families = {(span.font_name or "").lower() for span in spans if span.font_name}
        is_bold = any(
            "bold" in (span.font_name or "").lower() or bool((span.flags or 0) & 16)
            for span in spans
        )
        is_italic = any(
            "italic" in (span.font_name or "").lower()
            or "oblique" in (span.font_name or "").lower()
            or bool((span.flags or 0) & 2)
            for span in spans
        )
        return _BlockTypography(
            font_size=mean(font_sizes) if font_sizes else None,
            font_size_min=min(font_sizes) if font_sizes else None,
            font_size_max=max(font_sizes) if font_sizes else None,
            font_family_count=len(font_families),
            is_bold=is_bold,
            is_italic=is_italic,
        )

    @staticmethod
    def _page_gaps(page: Page) -> list[float]:
        return [
            following.bbox.y0 - block.bbox.y1
            for block, following in zip(page.blocks, page.blocks[1:])
        ]

    @staticmethod
    def _gap_between(first: Block | None, second: Block | None) -> float | None:
        if first is None or second is None:
            return None
        return second.bbox.y0 - first.bbox.y1

    @staticmethod
    def _percentile_rank(value: float | None, distribution: list[float]) -> float | None:
        if value is None or not distribution:
            return None
        return sum(item < value for item in distribution) / len(distribution)

    @staticmethod
    def _caps_ratio(text: str) -> float:
        letters = [character for character in text if character.isalpha()]
        return sum(character.isupper() for character in letters) / len(letters) if letters else 0.0

    @staticmethod
    def _character_ratio(text: str, characters: str) -> float:
        return sum(character in characters for character in text) / len(text) if text else 0.0

    @staticmethod
    def _alignment(block: Block, page: Page) -> str:
        page_width = page.width or (page.raw_bbox.width if page.raw_bbox else None)
        if not page_width:
            return "unknown"

        left_margin = block.bbox.x0
        right_margin = page_width - block.bbox.x1
        tolerance = max(page_width * 0.03, 1.0)
        if abs(left_margin - right_margin) <= tolerance:
            return "center"
        if right_margin <= tolerance:
            return "right"
        if block.bbox.width >= page_width * 0.8:
            return "justified"
        return "left"
