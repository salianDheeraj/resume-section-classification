from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from backend.models import Block, Page
from backend.core.headings.lexicon import HeadingLexicon, LexiconMatch

@dataclass(slots=True)
class HeadingScore:
    total: float
    lexical_score: float
    typography_score: float
    structural_score: float
    contextual_score: float
    reason_codes: list[str] = field(default_factory=list)
    accepted: bool = False
    lexicon_match: LexiconMatch | None = None

class HeadingConfidenceScorer:
    def score(
        self,
        block: Block,
        page: Page,
        page_median_font: float,
        ordered_blocks: list[Block],
        block_index: int,
        lexicon: HeadingLexicon
    ) -> HeadingScore:
        text = (block.text or "").strip()
        if not text:
            return HeadingScore(0.0, 0.0, 0.0, 0.0, 0.0, ["EMPTY_BLOCK"], False)

        word_count = len(text.split())
        if word_count > 6 or len(text) > 64:
            return HeadingScore(0.0, 0.0, 0.0, 0.0, 0.0, ["TOO_LONG_FOR_HEADING"], False)

        from backend.core.headings.normalizer import HeadingNormalizer
        normalizer = HeadingNormalizer()
        normalized = normalizer.normalize(text)
        
        # 1. Lexical Lookup
        matches = lexicon.fuzzy_lookup(normalized)
        best_match = matches[0] if matches else None
        
        lexical_score = 0.0
        reason_codes: list[str] = []
        is_exact = False
        is_fuzzy = False
        
        if best_match:
            if best_match.match_type == "exact":
                lexical_score = 0.95
                is_exact = True
                reason_codes.append("EXACT_MATCH")
                reason_codes.append("LEXICAL_MATCH")
            elif best_match.match_type in ("fuzzy", "prefix"):
                lexical_score = best_match.confidence
                is_fuzzy = True
                reason_codes.append("FUZZY_MATCH")
                reason_codes.append("LEXICAL_MATCH")

        # 2. Typography cues
        bold_cue = self._has_bold_cue(block)
        rel_font_cue = self._relative_font_cue(block, page_median_font)
        all_caps = text.isupper() and len(text) > 2
        
        typography_score = 0.0
        if bold_cue:
            typography_score += 0.40
            reason_codes.append("FONT_CUE")
        if rel_font_cue >= 0.5:
            typography_score += 0.25
            if "FONT_CUE" not in reason_codes:
                reason_codes.append("FONT_CUE")
        if all_caps:
            reason_codes.append("ALL_CAPS")

        # 3. Structural cues
        isolation_cue = self._spacing_isolation(page, ordered_blocks, block_index)
        short_line = len(block.lines) <= 2 and 1 <= word_count <= 5 and len(text) <= 48
        
        structural_score = 0.0
        if isolation_cue >= 0.5:
            structural_score += 0.25
            reason_codes.append("STRUCTURAL_ISOLATION")
        if short_line:
            structural_score += 0.10
            reason_codes.append("SHORT_LINE")

        # 4. Contextual cues (NEW)
        page_height = page.height or 1.0
        y0_percent = block.bbox.y0 / page_height
        is_footer = y0_percent >= 0.90
        
        contextual_score = 0.0
        if not is_footer:
            if block_index == 0:
                contextual_score += 0.05
                reason_codes.append("CONTEXT_PAGE_TOP")
            elif block_index > 0:
                prev_block = ordered_blocks[block_index - 1]
                gap = block.bbox.y0 - prev_block.bbox.y1
                if gap > page_height * 0.02:
                    contextual_score += 0.05
                    reason_codes.append("CONTEXT_PRECEDED_BY_GAP")

        # Check inline label
        inline_label = self._is_inline_label(block)
        if inline_label and not is_exact:
            reason_codes.append("INLINE_LABEL")
            return HeadingScore(0.0, 0.0, 0.0, 0.0, 0.0, reason_codes, False, best_match)

        # Composite logic:
        # A: EXACT_MATCH auto-accepts
        if is_exact:
            total = 0.95
            accepted = True
        # B: FUZZY/PREFIX lexical matches of high confidence accept
        elif is_fuzzy and lexical_score >= 0.75:
            total = lexical_score
            accepted = True
        # C: Visual heuristic fallback
        else:
            heuristic_visual = typography_score + structural_score
            if heuristic_visual >= 0.70:
                total = round(min(0.75 + (heuristic_visual * 0.15), 0.84), 4)
                accepted = True
            else:
                # If there's a weaker fuzzy match, we can boost it with some visual cues
                if is_fuzzy and (heuristic_visual >= 0.40):
                    total = round(max(lexical_score, 0.55 + heuristic_visual * 0.1), 4)
                    accepted = True
                else:
                    total = round(heuristic_visual, 4)
                    accepted = False

        return HeadingScore(
            total=total,
            lexical_score=lexical_score,
            typography_score=typography_score,
            structural_score=structural_score,
            contextual_score=contextual_score,
            reason_codes=list(dict.fromkeys(reason_codes)),
            accepted=accepted,
            lexicon_match=best_match
        )

    def _has_bold_cue(self, block: Block) -> bool:
        for line in block.lines:
            for span in line.spans:
                font_name = (span.font_name or "").lower()
                if "bold" in font_name or "semibold" in font_name or "black" in font_name:
                    return True
        return False

    def _relative_font_cue(self, block: Block, page_median_font: float) -> float:
        if page_median_font <= 0.0:
            return 0.0
        sizes = [span.font_size for line in block.lines for span in line.spans if span.font_size is not None]
        if not sizes:
            return 0.0
        block_median = float(median(sizes))
        ratio = block_median / page_median_font
        if ratio >= 1.35:
            return 1.0
        if ratio >= 1.2:
            return 0.75
        if ratio >= 1.1:
            return 0.5
        return 0.0

    def _spacing_isolation(self, page: Page, ordered_blocks: list[Block], block_index: int) -> float:
        page_height = page.height or 1.0
        limit = max(page_height * 0.02, 10.0)
        above_gap = 0.0
        below_gap = 0.0
        if block_index > 0:
            previous = ordered_blocks[block_index - 1]
            above_gap = max(0.0, ordered_blocks[block_index].bbox.y0 - previous.bbox.y1)
        if block_index + 1 < len(ordered_blocks):
            following = ordered_blocks[block_index + 1]
            below_gap = max(0.0, following.bbox.y0 - ordered_blocks[block_index].bbox.y1)
        return max(min(above_gap / limit, 1.0), min(below_gap / limit, 1.0))

    def _is_inline_label(self, block: Block) -> bool:
        text = (block.text or "").strip()
        if not text:
            return False
        if text.endswith(":"):
            words = text[:-1].split()
            return 1 <= len(words) <= 4 and all(len(w) <= 24 for w in words)
        return False
