from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.headings.base import HeadingDetector
from backend.core.headings.artifacts import save_heading_ingress_artifact, save_headings_artifact, save_root_anchors_artifact
from backend.core.pipeline import PipelineContext
from backend.models import Block, CandidateHeading, Document, Page, ParseTrace, Region, SectionType
from backend.storage.artifacts import ArtifactStore
from backend.core.validation import ValidationMode, FailureTaxonomy, assert_invariant

from backend.core.headings.lexicon import HeadingLexicon, CANONICAL_HEADINGS
from backend.core.headings.normalizer import HeadingNormalizer
from backend.core.headings.scorer import HeadingConfidenceScorer

LOGGER = logging.getLogger(__name__)

# Preserve legacy HEADING_ALIASES and SECTION_TYPE_MAPPING for backward compatibility and fallback
HEADING_ALIASES: dict[str, str] = {alias: val[0] for alias, val in CANONICAL_HEADINGS.items()}
SECTION_TYPE_MAPPING: dict[str, SectionType] = {alias: val[1] for alias, val in CANONICAL_HEADINGS.items()}

@dataclass(slots=True)
class HeadingDetectionResult:
    candidate_headings: list[CandidateHeading]
    rejected_candidates: list[dict[str, Any]]
    page_debug: list[dict[str, Any]]


@dataclass(slots=True)
class HeadingDetectionStage(HeadingDetector):
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        heading_ingress = _build_heading_ingress_trace(document)
        detected = detect_headings(document, context)
        root_anchor_trace = _build_root_anchor_trace(document, detected.candidate_headings)
        result = document.model_copy(deep=True)
        result.candidate_headings = detected.candidate_headings
        result.metadata = dict(result.metadata)
        result.metadata["headings"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "candidate_count": len(detected.candidate_headings),
            "rejected_candidate_count": len(detected.rejected_candidates),
            "promoted_root_anchor_count": len(root_anchor_trace.get("promoted_root_anchors", [])),
            "pages": detected.page_debug,
            "rejected_candidates": detected.rejected_candidates,
            "root_anchor_trace": root_anchor_trace,
            "ingress_trace": heading_ingress,
        }
        result.traces.append(
            ParseTrace(
                document_id=result.document_id,
                stage="headings",
                event="candidate_headings_detected",
                created_at=datetime.now(timezone.utc),
                details={
                    "candidate_count": len(detected.candidate_headings),
                    "rejected_candidate_count": len(detected.rejected_candidates),
                },
            )
        )
        LOGGER.debug(
            "headings detected document=%s candidates=%s rejected=%s",
            result.document_id,
            len(detected.candidate_headings),
            len(detected.rejected_candidates),
        )
        if self.store is not None:
            save_heading_ingress_artifact(self.store, result, heading_ingress)
            save_headings_artifact(self.store, result)
            save_root_anchors_artifact(self.store, result, root_anchor_trace)
        return result


def detect_headings(document: Document, context: PipelineContext | None = None) -> HeadingDetectionResult:
    if context is None:
        from pathlib import Path
        context = PipelineContext(run_id="test", parser_version="test", storage_root=Path("."))
    block_lookup = _block_lookup(document)
    region_lookup = _region_lookup(document)
    block_order = _block_order(document)
    candidate_headings: list[CandidateHeading] = []
    rejected_candidates: list[dict[str, Any]] = []
    page_debug: list[dict[str, Any]] = []

    lexicon = HeadingLexicon()
    scorer = HeadingConfidenceScorer()
    normalizer = HeadingNormalizer()

    for page in document.pages:
        page_candidates: list[dict[str, Any]] = []
        page_rejected: list[dict[str, Any]] = []
        page_median_font = _page_median_font_size(page)
        ordered_blocks = sorted(page.blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index))
        for block_index, block in enumerate(ordered_blocks):
            text = (block.text or "").strip()
            normalized_text = normalizer.normalize(text)
            if not normalized_text or _too_long_to_be_heading(text):
                continue

            h_score = scorer.score(
                block=block,
                page=page,
                page_median_font=page_median_font,
                ordered_blocks=ordered_blocks,
                block_index=block_index,
                lexicon=lexicon,
            )
            
            if not h_score.accepted:
                page_rejected.append(
                    {
                        "text": text,
                        "normalized_text": normalized_text,
                        "page_index": page.page_index,
                        "block_id": block.block_id,
                        "score": round(h_score.total, 4),
                        "reason_codes": h_score.reason_codes,
                    }
                )
                continue

            best_match = h_score.lexicon_match
            heading_title = best_match.canonical_label if best_match else _display_heading_title(text)
            section_type = best_match.section_type if best_match else SectionType.UNKNOWN
            region_id = _find_region_id_for_block(block.block_id, region_lookup)
            
            candidate = CandidateHeading(
                text=heading_title,
                normalized_text=normalized_text,
                section_type=section_type,
                page_index=page.page_index,
                bbox=block.bbox.model_copy(deep=True),
                raw_bbox=block.raw_bbox.model_copy(deep=True) if block.raw_bbox else block.bbox.model_copy(deep=True),
                normalized_bbox=block.normalized_bbox.model_copy(deep=True) if block.normalized_bbox else None,
                score=round(h_score.total, 4),
                reason_codes=h_score.reason_codes,
                source_node_id=block.block_id,
                region_id=region_id,
                trace_ids=[],
            )
            candidate_headings.append(candidate)
            
            lexical_match = "LEXICAL_MATCH" in candidate.reason_codes
            heading_valid = is_strong_section_anchor(candidate, block, page)
            promotion_reason = "LEXICAL" if lexical_match else ("VISUAL" if heading_valid else "HEURISTIC")
            page_candidates.append(
                {
                    "text": candidate.text,
                    "normalized_text": candidate.normalized_text,
                    "section_type": candidate.section_type.value,
                    "block_id": block.block_id,
                    "region_id": candidate.region_id,
                    "score": round(candidate.score, 4),
                    "reason_codes": candidate.reason_codes,
                    "lexical_match": lexical_match,
                    "heading_valid": heading_valid,
                    "visual_confidence": round(candidate.score, 4),
                    "promotion_reason": promotion_reason,
                }
            )

        page_debug.append(
            {
                "page_index": page.page_index,
                "median_font_size": round(page_median_font, 4),
                "candidates": page_candidates,
                "rejected_candidates": page_rejected,
            }
        )
        rejected_candidates.extend(page_rejected)

    candidate_headings.sort(key=lambda item: (item.page_index, block_order.get(item.source_node_id or "", 10**9), item.heading_id))
    
    # Check READING_ORDER_DISCONTINUITY for candidates
    prev_order = -1
    for candidate in candidate_headings:
        curr_order = block_order.get(candidate.source_node_id or "", 10**9)
        assert_invariant(
            curr_order >= prev_order,
            context.validation_mode,
            FailureTaxonomy.READING_ORDER_DISCONTINUITY,
            "headings",
            f"Heading {candidate.heading_id} violates reading order sequence.",
            affected_ids=[candidate.heading_id],
            violations_record=context.violations,
        )
        prev_order = curr_order
        
        # Check ANCHOR_EMBEDDED_IN_CONTENT for promoted root anchors
        if "LEXICAL_MATCH" in candidate.reason_codes or is_strong_section_anchor(candidate, block_lookup.get(candidate.source_node_id or ""), None):
            block = block_lookup.get(candidate.source_node_id or "")
            if block:
                assert_invariant(
                    len(block.lines) <= 2,
                    context.validation_mode,
                    FailureTaxonomy.ANCHOR_EMBEDDED_IN_CONTENT,
                    "headings",
                    f"Promoted heading {candidate.heading_id} is embedded inside a large content block.",
                    affected_ids=[candidate.heading_id],
                    source_lineage=[block.block_id],
                    violations_record=context.violations,
                )

    return HeadingDetectionResult(
        candidate_headings=candidate_headings,
        rejected_candidates=rejected_candidates,
        page_debug=page_debug,
    )


def _build_heading_ingress_trace(document: Document) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    block_count = 0

    for page in document.pages:
        page_median_font = _page_median_font_size(page)
        ordered_blocks = sorted(page.blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index))
        block_entries: list[dict[str, Any]] = []
        for block_index, block in enumerate(ordered_blocks):
            block_count += 1
            text = (block.text or "").strip()
            normalized_text = normalize_heading_text(text)
            entry = _describe_heading_ingress_block(
                block=block,
                page=page,
                page_median_font=page_median_font,
                ordered_blocks=ordered_blocks,
                block_index=block_index,
                text=text,
                normalized_text=normalized_text,
            )
            block_entries.append(entry)

        pages.append(
            {
                "page_index": page.page_index,
                "page_height": page.height,
                "page_width": page.width,
                "median_font_size": round(page_median_font, 4),
                "blocks": block_entries,
            }
        )

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "block_count": block_count,
        "pages": pages,
    }


def _build_root_anchor_trace(document: Document, candidate_headings: list[CandidateHeading]) -> dict[str, Any]:
    block_lookup = _block_lookup(document)
    page_lookup = {page.page_index: page for page in document.pages}
    promoted_root_anchors: list[dict[str, Any]] = []
    filtered_headings: list[dict[str, Any]] = []

    for heading in candidate_headings:
        block = block_lookup.get(heading.source_node_id or "")
        page = page_lookup.get(heading.page_index)
        promoted = bool(block and page and is_strong_section_anchor(heading, block, page))
        trace_record = {
            "heading_id": heading.heading_id,
            "text": heading.text,
            "normalized_text": heading.normalized_text,
            "page_index": heading.page_index,
            "block_id": heading.source_node_id,
            "region_id": heading.region_id,
            "score": heading.score,
            "reason_codes": list(heading.reason_codes),
            "promoted": promoted,
        }
        if promoted:
            promoted_root_anchors.append(trace_record)
        else:
            filtered_headings.append(trace_record)

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "promoted_root_anchors": promoted_root_anchors,
        "filtered_headings": filtered_headings,
    }


def _describe_heading_ingress_block(
    *,
    block: Block,
    page: Page,
    page_median_font: float,
    ordered_blocks: list[Block],
    block_index: int,
    text: str,
    normalized_text: str,
) -> dict[str, Any]:
    token_count = len(text.split()) if text else 0
    uppercase_letters = sum(1 for char in text if char.isalpha() and char.isupper())
    alphabetic_letters = sum(1 for char in text if char.isalpha())
    uppercase_ratio = round((uppercase_letters / alphabetic_letters), 4) if alphabetic_letters else 0.0
    sizes = [span.font_size for line in block.lines for span in line.spans if span.font_size is not None]
    block_median_font = float(median(sizes)) if sizes else 0.0
    font_delta = round(block_median_font - page_median_font, 4)
    too_long = _too_long_to_be_heading(text)
    
    lexicon = HeadingLexicon()
    scorer = HeadingConfidenceScorer()
    
    inline_label = False
    short_line = False
    bold_cue = False
    relative_font_cue = 0.0
    isolation_cue = 0.0
    alignment_features = {
        "left_ratio": round((block.bbox.x0 / page.width), 4) if page.width else 0.0,
        "width_ratio": round((block.bbox.width / page.width), 4) if page.width else 0.0,
        "top_ratio": round((block.bbox.y0 / page.height), 4) if page.height else 0.0,
    }

    if not normalized_text:
        path = "skipped_empty"
        skip_reason = "EMPTY_TEXT"
        evaluated = False
        score = 0.0
        reason_codes: list[str] = []
    elif too_long:
        path = "skipped_too_long"
        skip_reason = "TOO_LONG"
        evaluated = False
        score = 0.0
        reason_codes = []
    else:
        h_score = scorer.score(
            block=block,
            page=page,
            page_median_font=page_median_font,
            ordered_blocks=ordered_blocks,
            block_index=block_index,
            lexicon=lexicon
        )
        score = h_score.total
        reason_codes = h_score.reason_codes
        evaluated = True
        
        inline_label = scorer._is_inline_label(block)
        short_line = len(block.lines) <= 2 and 1 <= token_count <= 5 and len(text) <= 48
        bold_cue = scorer._has_bold_cue(block)
        relative_font_cue = scorer._relative_font_cue(block, page_median_font)
        isolation_cue = scorer._spacing_isolation(page, ordered_blocks, block_index)
        
        if h_score.accepted:
            path = "accepted_exact" if "EXACT_MATCH" in reason_codes else "accepted_heuristic"
            skip_reason = None
        else:
            path = "rejected_below_threshold"
            skip_reason = "LOW_HEADING_SCORE"

    return {
        "block_id": block.block_id,
        "page_index": page.page_index,
        "block_index": block.block_index,
        "order_index": block_index,
        "evaluated_for_heading_candidacy": evaluated,
        "skip_reason": skip_reason,
        "final_detector_path": path,
        "normalized_text": normalized_text,
        "text_preview": text[:160],
        "token_count": token_count,
        "uppercase_ratio": uppercase_ratio,
        "page_median_font_size": round(page_median_font, 4),
        "block_median_font_size": round(block_median_font, 4),
        "font_delta": font_delta,
        "line_count": len(block.lines),
        "span_count": sum(len(line.spans) for line in block.lines),
        "alias_hits": [],  # deprecated field, return empty
        "exact_match": "EXACT_MATCH" in reason_codes,
        "inline_label": inline_label,
        "short_line": short_line,
        "bold_cue": bold_cue,
        "relative_font_cue": round(relative_font_cue, 4),
        "isolation_cue": round(isolation_cue, 4),
        "alignment_features": alignment_features,
        "score": round(score, 4),
        "reason_codes": reason_codes,
    }


def normalize_heading_text(text: str) -> str:
    from backend.core.headings.normalizer import HeadingNormalizer
    return HeadingNormalizer().normalize(text)


def classify_section_type(normalized_text: str) -> SectionType:
    lexicon = HeadingLexicon()
    match = lexicon.lookup(normalized_text)
    if match:
        return match.section_type
    return SectionType.UNKNOWN


def is_strong_section_anchor(heading: CandidateHeading, block: Block, page: Page, debug: bool = False) -> bool:
    import os
    import sys
    enable_debug = debug or os.getenv("SEMFUSION_DEBUG_TRANSITIONS") == "1"
    
    if not block or not page or page.height is None or page.height <= 0:
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: REJECTED - Invalid block/page context"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return False
    
    text = (block.text or "").strip()
    word_count = len(text.split())
    page_height = float(page.height)
    is_lexical = "LEXICAL_MATCH" in (heading.reason_codes or [])
    is_exact = "EXACT_MATCH" in (heading.reason_codes or [])
    has_font = "FONT_CUE" in (heading.reason_codes or [])
    has_isolation = "STRUCTURAL_ISOLATION" in (heading.reason_codes or [])
    y0_percent = (block.bbox.y0 / page_height) * 100
    
    if is_lexical:
        if word_count > 6:
            if enable_debug:
                msg = f"[ANCHOR] {heading.text}: REJECTED - LEXICAL but {word_count} words > 6"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            return False
        if block.bbox.y0 > page_height * 0.9:
            if enable_debug:
                msg = f"[ANCHOR] {heading.text}: REJECTED - LEXICAL but at y0={y0_percent:.1f}% (bottom of page)"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            return False
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: STRONG ✓ (LEXICAL_MATCH, {word_count} words, y0={y0_percent:.1f}%)"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return True

    if heading.score >= 0.85:
        if word_count > 5:
            if enable_debug:
                msg = f"[ANCHOR] {heading.text}: REJECTED - Score {heading.score:.2f} >= 0.85 but {word_count} words > 5"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            return False
        if block.bbox.y0 > page_height * 0.8:
            if enable_debug:
                msg = f"[ANCHOR] {heading.text}: REJECTED - Score {heading.score:.2f} >= 0.85 but at y0={y0_percent:.1f}% (> 80%)"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            return False
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: STRONG ✓ (Score {heading.score:.2f}, {word_count} words, y0={y0_percent:.1f}%)"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return True

    if not is_exact:
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: REJECTED - Score {heading.score:.2f} < 0.85 AND not EXACT_MATCH"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return False

    if word_count > 5:
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: REJECTED - EXACT_MATCH + {word_count} words > 5"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return False

    if block.bbox.y0 > page_height * 0.8:
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: REJECTED - EXACT_MATCH at y0={y0_percent:.1f}% (> 80%)"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return False

    if not (has_font or has_isolation):
        if enable_debug:
            msg = f"[ANCHOR] {heading.text}: REJECTED - EXACT_MATCH but no FONT_CUE or ISOLATION (codes: {heading.reason_codes})"
            print(msg, file=sys.stderr)
            sys.stderr.flush()
        return False
    
    if enable_debug:
        signals = []
        if has_font:
            signals.append("FONT_CUE")
        if has_isolation:
            signals.append("ISOLATION")
        msg = f"[ANCHOR] {heading.text}: STRONG ✓ (EXACT_MATCH + {'+'.join(signals)}, {word_count} words, y0={y0_percent:.1f}%)"
        print(msg, file=sys.stderr)
        sys.stderr.flush()
    
    return True


def _display_heading_title(text: str) -> str:
    stripped = re.sub(r"\s+", " ", text).strip()
    if not stripped:
        return ""
    return stripped[:1].upper() + stripped[1:]


def _block_lookup(document: Document) -> dict[str, Block]:
    lookup: dict[str, Block] = {}
    for page in document.pages:
        for block in page.blocks:
            lookup[block.block_id] = block
    return lookup


def _region_lookup(document: Document) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for region in document.regions:
        for block_id in region.block_ids:
            lookup[block_id] = region.region_id
    return lookup


def _find_region_id_for_block(block_id: str, region_lookup: dict[str, str]) -> str | None:
    return region_lookup.get(block_id)


def _block_order(document: Document) -> dict[str, int]:
    order: dict[str, int] = {}
    if document.reading_order_nodes:
        for node in sorted(document.reading_order_nodes, key=lambda item: item.order_index):
            order[node.block_id] = node.order_index
        return order
    index = 0
    for page in document.pages:
        for block in sorted(page.blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index)):
            order[block.block_id] = index
            index += 1
    return order


def _page_median_font_size(page: Page) -> float:
    sizes = [span.font_size for block in page.blocks for line in block.lines for span in line.spans if span.font_size is not None]
    return float(median(sizes)) if sizes else 0.0


def _too_long_to_be_heading(text: str) -> bool:
    return len(text.split()) > 6 or len(text) > 64