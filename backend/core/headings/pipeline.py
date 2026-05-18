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

LOGGER = logging.getLogger(__name__)

# Maps normalized text to display heading title
HEADING_ALIASES: dict[str, str] = {
    "summary": "Summary",
    "professional summary": "Summary",
    "profile": "Profile",
    "objective": "Objective",
    "career objective": "Career Objective",
    "experience": "Experience",
    "work experience": "Experience",
    "professional experience": "Experience",
    "employment history": "Experience",
    "education": "Education",
    "academic background": "Education",
    "qualification": "Education",
    "education qualification": "Education Qualification",
    "skills": "Skills",
    "technical skills": "Skills",
    "core competencies": "Skills",
    "projects": "Projects",
    "selected projects": "Projects",
    "certifications": "Certifications",
    "certificates": "Certifications",
    "awards": "Awards",
    "honors": "Awards",
    "achievements": "Achievements",
    "publications": "Publications",
    "volunteer": "Volunteer",
    "volunteer experience": "Volunteer",
    "internship": "Internship",
    "internships": "Internship",
    "co curricular": "Co-Curricular",
    "cocurricular": "Co-Curricular",
    "extracurricular": "Co-Curricular",
    "activities": "Co-Curricular",
    "leadership": "Leadership",
    "interests": "Interests",
    "languages": "Languages",
    "personal details": "Personal Details",
    "contact": "Personal Details",
    "about me": "Personal Details",
    "image": "Image",
    "photo": "Image",
}

# Maps normalized heading text to specific SectionType enum values
SECTION_TYPE_MAPPING: dict[str, SectionType] = {
    # Personal details
    "personal details": SectionType.PERSONAL_DETAILS,
    "contact": SectionType.PERSONAL_DETAILS,
    "about me": SectionType.PERSONAL_DETAILS,
    "profile": SectionType.PERSONAL_DETAILS,
    
    # Career objective
    "objective": SectionType.CAREER_OBJECTIVE,
    "career objective": SectionType.CAREER_OBJECTIVE,
    "summary": SectionType.CAREER_OBJECTIVE,
    "professional summary": SectionType.CAREER_OBJECTIVE,
    
    # Education qualification
    "education": SectionType.EDUCATION_QUALIFICATION,
    "academic background": SectionType.EDUCATION_QUALIFICATION,
    "qualification": SectionType.EDUCATION_QUALIFICATION,
    "education qualification": SectionType.EDUCATION_QUALIFICATION,
    
    # Technical skills
    "skills": SectionType.TECHNICAL_SKILLS,
    "technical skills": SectionType.TECHNICAL_SKILLS,
    "core competencies": SectionType.TECHNICAL_SKILLS,
    
    # Projects
    "projects": SectionType.PROJECT,
    "selected projects": SectionType.PROJECT,
    
    # Internship
    "internship": SectionType.INTERNSHIP,
    "internships": SectionType.INTERNSHIP,
    
    # Co-curricular
    "co curricular": SectionType.CO_CURRICULAR,
    "cocurricular": SectionType.CO_CURRICULAR,
    "extracurricular": SectionType.CO_CURRICULAR,
    "activities": SectionType.CO_CURRICULAR,
    "leadership": SectionType.CO_CURRICULAR,
    
    # Image
    "image": SectionType.IMAGE,
    "photo": SectionType.IMAGE,
    
    # Achievement/Awards
    "achievements": SectionType.ACHIEVEMENT,
    "awards": SectionType.ACHIEVEMENT,
    "honors": SectionType.ACHIEVEMENT,
    "certifications": SectionType.ACHIEVEMENT,
    "certificates": SectionType.ACHIEVEMENT,
    "publications": SectionType.ACHIEVEMENT,
    
    # Experience (catch-all for work-related)
    "experience": SectionType.EXPERIENCE,
    "work experience": SectionType.EXPERIENCE,
    "professional experience": SectionType.EXPERIENCE,
    "employment history": SectionType.EXPERIENCE,
}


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

    for page in document.pages:
        page_candidates: list[dict[str, Any]] = []
        page_rejected: list[dict[str, Any]] = []
        page_median_font = _page_median_font_size(page)
        ordered_blocks = sorted(page.blocks, key=lambda item: (item.bbox.y0, item.bbox.x0, item.block_index))
        for block_index, block in enumerate(ordered_blocks):
            text = (block.text or "").strip()
            normalized_text = normalize_heading_text(text)
            if not normalized_text or _too_long_to_be_heading(text):
                continue

            score, reason_codes, accepted = _score_heading_candidate(
                block=block,
                page=page,
                page_median_font=page_median_font,
                ordered_blocks=ordered_blocks,
                block_index=block_index,
            )
            if not accepted:
                page_rejected.append(
                    {
                        "text": text,
                        "normalized_text": normalized_text,
                        "page_index": page.page_index,
                        "block_id": block.block_id,
                        "score": round(score, 4),
                        "reason_codes": reason_codes,
                    }
                )
                continue

            heading_title = HEADING_ALIASES.get(normalized_text, _display_heading_title(text))
            section_type = classify_section_type(normalized_text)
            region_id = _find_region_id_for_block(block.block_id, region_lookup)
            candidate = CandidateHeading(
                text=heading_title,
                normalized_text=normalized_text,
                section_type=section_type,
                page_index=page.page_index,
                bbox=block.bbox.model_copy(deep=True),
                raw_bbox=block.raw_bbox.model_copy(deep=True) if block.raw_bbox else block.bbox.model_copy(deep=True),
                normalized_bbox=block.normalized_bbox.model_copy(deep=True) if block.normalized_bbox else None,
                score=round(score, 4),
                reason_codes=reason_codes,
                source_node_id=block.block_id,
                region_id=region_id,
                trace_ids=[],
            )
            candidate_headings.append(candidate)
            # Augment debug payload with lexical vs visual signals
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
    alias_hits = [alias for alias in HEADING_ALIASES if alias in normalized_text]
    too_long = _too_long_to_be_heading(text)
    exact_match = normalized_text in HEADING_ALIASES
    inline_label = _is_inline_label(block) if not exact_match else False
    short_line = _is_short_heading(block)
    bold_cue = _has_bold_cue(block)
    relative_font_cue = _relative_font_cue(block, page_median_font)
    isolation_cue = _spacing_isolation(page, ordered_blocks, block_index)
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
        score, reason_codes, accepted = _score_heading_candidate(
            block=block,
            page=page,
            page_median_font=page_median_font,
            ordered_blocks=ordered_blocks,
            block_index=block_index,
        )
        evaluated = True
        if accepted:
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
        "alias_hits": alias_hits,
        "exact_match": exact_match,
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
    lowered = text.lower().strip()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip()


def classify_section_type(normalized_text: str) -> SectionType:
    """
    Classify a normalized heading text into a specific SectionType.
    
    Returns the mapped SectionType if found in SECTION_TYPE_MAPPING,
    otherwise returns SectionType.UNKNOWN.
    """
    return SECTION_TYPE_MAPPING.get(normalized_text, SectionType.UNKNOWN)


def _score_heading_candidate(
    *,
    block: Block,
    page: Page,
    page_median_font: float,
    ordered_blocks: list[Block],
    block_index: int,
) -> tuple[float, list[str], bool]:
    normalized_text = normalize_heading_text(block.text or "")
    exact_match = normalized_text in HEADING_ALIASES
    # Only check inline_label for non-exact-matches
    inline_label = _is_inline_label(block) if not exact_match else False
    short_line = _is_short_heading(block)
    bold_cue = _has_bold_cue(block)
    relative_font_cue = _relative_font_cue(block, page_median_font)
    isolation_cue = _spacing_isolation(page, ordered_blocks, block_index)

    reason_codes: list[str] = []
    score = 0.0

    if exact_match and not inline_label:
        # Lexical-first: exact lexical matches are authoritative anchors.
        # Mark lexical match and accept regardless of weak visual cues.
        score = 0.95
        reason_codes.append("EXACT_MATCH")
        reason_codes.append("LEXICAL_MATCH")
        # Still record visual cues as secondary signals
        if bold_cue or relative_font_cue >= 0.5:
            reason_codes.append("FONT_CUE")
        if isolation_cue >= 0.5:
            reason_codes.append("STRUCTURAL_ISOLATION")
        if short_line:
            reason_codes.append("SHORT_LINE")
        return min(score, 1.0), reason_codes, True

    heuristic_score = 0.0
    if bold_cue:
        heuristic_score += 0.4
        reason_codes.append("FONT_CUE")
    if relative_font_cue >= 0.5:
        heuristic_score += 0.25
        if "FONT_CUE" not in reason_codes:
            reason_codes.append("FONT_CUE")
    if isolation_cue >= 0.5:
        heuristic_score += 0.25
        reason_codes.append("STRUCTURAL_ISOLATION")
    if short_line:
        heuristic_score += 0.1

    if heuristic_score >= 0.7:
        return min(0.75 + (heuristic_score * 0.15), 0.84), reason_codes, True

    return max(heuristic_score, 0.0), reason_codes, False


def _page_median_font_size(page: Page) -> float:
    sizes = [span.font_size for block in page.blocks for line in block.lines for span in line.spans if span.font_size is not None]
    return float(median(sizes)) if sizes else 0.0


def _has_bold_cue(block: Block) -> bool:
    for line in block.lines:
        for span in line.spans:
            font_name = (span.font_name or "").lower()
            if "bold" in font_name or "semibold" in font_name or "black" in font_name:
                return True
    return False


def _relative_font_cue(block: Block, page_median_font: float) -> float:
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


def _spacing_isolation(page: Page, ordered_blocks: list[Block], block_index: int) -> float:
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


def _is_inline_label(block: Block) -> bool:
    """
    Detect short inline labels (e.g., "Languages:", "Frameworks:") which should
    not be promoted to top-level anchors.
    """
    text = (block.text or "").strip()
    if not text:
        return False
    # Trailing colon strongly indicates an inline label (e.g., "Languages:")
    if text.endswith(":"):
        words = text[:-1].split()
        return 1 <= len(words) <= 4 and all(len(w) <= 24 for w in words)
    # Do not classify single-word headings (e.g., "PROJECTS") as inline labels
    # unless they contain explicit punctuation like a trailing colon.
    return False


def _is_short_heading(block: Block) -> bool:
    text = (block.text or "").strip()
    return len(block.lines) <= 2 and 1 <= len(text.split()) <= 5 and len(text) <= 48


def _too_long_to_be_heading(text: str) -> bool:
    return len(text.split()) > 6 or len(text) > 64


def is_strong_section_anchor(heading: CandidateHeading, block: Block, page: Page, debug: bool = False) -> bool:
    """
    Determine if a heading is strong enough to anchor a root-level section.
    
    A strong section anchor must:
    - Have high confidence (score ≥0.85), OR
    - Be exact match + (high font ratio OR high isolation)
    - Be short (≤5 words)
    - Not be buried mid-page (y0 < 80% page height)
    
    Returns True only if multiple conditions align.
    """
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
    
    # Lexical-first: if the candidate is a lexical match for a known
    # resume heading, promote it as a strong anchor regardless of weak
    # visual cues. Still avoid promoting inline labels or very long
    # phrases.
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

    # High confidence check (visual-first)
    if heading.score >= 0.85:
        # Must still be short
        if word_count > 5:
            if enable_debug:
                msg = f"[ANCHOR] {heading.text}: REJECTED - Score {heading.score:.2f} >= 0.85 but {word_count} words > 5"
                print(msg, file=sys.stderr)
                sys.stderr.flush()
            return False
        # Must not be buried mid-page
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

    # For lower confidence, require EXACT_MATCH + strong supporting signals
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

    # Check for strong supporting signals in reason codes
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