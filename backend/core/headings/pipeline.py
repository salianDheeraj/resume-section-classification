from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median
from typing import Any

from backend.core.headings.base import HeadingDetector
from backend.core.headings.artifacts import save_headings_artifact
from backend.core.pipeline import PipelineContext
from backend.models import Block, CandidateHeading, Document, Page, ParseTrace, Region
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)

HEADING_ALIASES: dict[str, str] = {
    "summary": "Summary",
    "professional summary": "Summary",
    "profile": "Profile",
    "objective": "Objective",
    "experience": "Experience",
    "work experience": "Experience",
    "professional experience": "Experience",
    "employment history": "Experience",
    "education": "Education",
    "academic background": "Education",
    "skills": "Skills",
    "technical skills": "Skills",
    "core competencies": "Skills",
    "projects": "Projects",
    "selected projects": "Projects",
    "certifications": "Certifications",
    "certificates": "Certifications",
    "awards": "Awards",
    "honors": "Awards",
    "publications": "Publications",
    "volunteer": "Volunteer",
    "volunteer experience": "Volunteer",
    "leadership": "Leadership",
    "interests": "Interests",
    "activities": "Activities",
    "languages": "Languages",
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
        detected = detect_headings(document)
        result = document.model_copy(deep=True)
        result.candidate_headings = detected.candidate_headings
        result.metadata = dict(result.metadata)
        result.metadata["headings"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "candidate_count": len(detected.candidate_headings),
            "rejected_candidate_count": len(detected.rejected_candidates),
            "pages": detected.page_debug,
            "rejected_candidates": detected.rejected_candidates,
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
            save_headings_artifact(self.store, result)
        return result


def detect_headings(document: Document) -> HeadingDetectionResult:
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
            region_id = _find_region_id_for_block(block.block_id, region_lookup)
            candidate = CandidateHeading(
                text=heading_title,
                normalized_text=normalized_text,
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
            page_candidates.append(
                {
                    "text": candidate.text,
                    "normalized_text": candidate.normalized_text,
                    "block_id": block.block_id,
                    "region_id": candidate.region_id,
                    "score": round(candidate.score, 4),
                    "reason_codes": candidate.reason_codes,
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
    return HeadingDetectionResult(
        candidate_headings=candidate_headings,
        rejected_candidates=rejected_candidates,
        page_debug=page_debug,
    )


def normalize_heading_text(text: str) -> str:
    lowered = text.lower().strip()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip()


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
    short_line = _is_short_heading(block)
    bold_cue = _has_bold_cue(block)
    relative_font_cue = _relative_font_cue(block, page_median_font)
    isolation_cue = _spacing_isolation(page, ordered_blocks, block_index)

    reason_codes: list[str] = []
    score = 0.0

    if exact_match:
        score = 0.88
        reason_codes.append("EXACT_MATCH")
        if bold_cue or relative_font_cue >= 0.5:
            score += 0.06
            reason_codes.append("FONT_CUE")
        if isolation_cue >= 0.5:
            score += 0.04
            reason_codes.append("STRUCTURAL_ISOLATION")
        if short_line:
            score += 0.02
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


def _is_short_heading(block: Block) -> bool:
    text = (block.text or "").strip()
    return len(block.lines) <= 2 and 1 <= len(text.split()) <= 5 and len(text) <= 48


def _too_long_to_be_heading(text: str) -> bool:
    return len(text.split()) > 6 or len(text) > 64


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