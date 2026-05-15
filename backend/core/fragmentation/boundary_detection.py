from __future__ import annotations

import re
from dataclasses import dataclass
from statistics import median

from backend.models import Line

from .models import BoundaryEvent, BoundaryEventType, BoundaryFamily, line_height, line_text

_CANONICAL_HEADING_ALIASES: set[str] = {
    "summary",
    "professional summary",
    "profile",
    "objective",
    "career objective",
    "experience",
    "work experience",
    "professional experience",
    "employment history",
    "education",
    "qualification",
    "education qualification",
    "skills",
    "technical skills",
    "projects",
    "internship",
    "internships",
    "achievements",
    "certifications",
    "personal details",
    "contact",
    "co curricular & extra curricular activities",
}

_BULLET_PATTERN = re.compile(r"^\s*(?:[-*•◦▪●]|\d+[.)])\s+")
_CONTACT_PATTERN = re.compile(
    r"(@|\b(?:https?://|www\.)\b|\b\d{3}[\s-]?\d{3}[\s-]?\d{4}\b|\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b)",
    re.IGNORECASE,
)
_PUNCTUATION_PATTERN = re.compile(r"[,:;.!?]")


@dataclass(slots=True)
class LineFeatures:
    line_id: str
    line_index: int
    x0: float
    x1: float
    y0: float
    y1: float
    width: float
    height: float
    dominant_font: str
    median_font_size: float
    bold_ratio: float
    uppercase_ratio: float
    token_count: int
    has_terminal_punctuation: bool
    is_bullet: bool
    alignment: str
    heading_alias_match: bool
    contact_like: bool
    contact_label_like: bool


@dataclass(slots=True)
class BlockProfile:
    page_width: float
    y_gap_median: float
    line_height_median: float
    x0_median: float


@dataclass(slots=True)
class BoundaryDetectionResult:
    events: list[BoundaryEvent]
    should_split: bool
    split_reason: str
    suppressed_reasons: list[str]


def build_block_profile(lines: list[Line], *, page_width: float) -> BlockProfile:
    if not lines:
        return BlockProfile(page_width=page_width, y_gap_median=0.0, line_height_median=1.0, x0_median=0.0)

    heights = [line_height(line) for line in lines]
    x0_values = [line.bbox.x0 for line in lines]
    gaps: list[float] = []
    for prev_line, current_line in zip(lines, lines[1:]):
        gap = current_line.bbox.y0 - prev_line.bbox.y1
        if gap > 0:
            gaps.append(gap)

    return BlockProfile(
        page_width=page_width,
        y_gap_median=median(gaps) if gaps else 0.0,
        line_height_median=median(heights) if heights else 1.0,
        x0_median=median(x0_values) if x0_values else 0.0,
    )


def extract_line_features(line: Line, *, page_width: float) -> LineFeatures:
    text = line_text(line).strip()
    spans = list(line.spans)

    font_names = [span.font_name.strip().lower() for span in spans if span.font_name]
    dominant_font = font_names[0] if font_names else ""

    font_sizes = [float(span.font_size) for span in spans if span.font_size is not None]
    median_font_size = median(font_sizes) if font_sizes else 0.0

    bold_flags = [1.0 for span in spans if _is_bold_span(span.font_name, span.flags)]
    bold_ratio = sum(bold_flags) / max(len(spans), 1)

    letters = [char for char in text if char.isalpha()]
    uppercase_letters = [char for char in letters if char.isupper()]
    uppercase_ratio = (len(uppercase_letters) / len(letters)) if letters else 0.0

    tokens = [token for token in re.split(r"\s+", text) if token]
    normalized_text = normalize_heading_text(text)
    contact_like = bool(_CONTACT_PATTERN.search(text))
    contact_label_like = normalized_text in {"address", "email id", "email", "phone", "mobile", "contact"}

    return LineFeatures(
        line_id=line.line_id,
        line_index=line.line_index,
        x0=line.bbox.x0,
        x1=line.bbox.x1,
        y0=line.bbox.y0,
        y1=line.bbox.y1,
        width=max(line.bbox.x1 - line.bbox.x0, 0.0),
        height=max(line.bbox.y1 - line.bbox.y0, 1.0),
        dominant_font=dominant_font,
        median_font_size=median_font_size,
        bold_ratio=bold_ratio,
        uppercase_ratio=uppercase_ratio,
        token_count=len(tokens),
        has_terminal_punctuation=bool(_PUNCTUATION_PATTERN.search(text[-1:] if text else "")),
        is_bullet=bool(_BULLET_PATTERN.match(text)),
        alignment=_line_alignment(line.bbox.x0, line.bbox.x1, page_width),
        heading_alias_match=normalized_text in _CANONICAL_HEADING_ALIASES,
        contact_like=contact_like,
        contact_label_like=contact_label_like,
    )


def detect_boundary_events(
    prev_line: Line,
    current_line: Line,
    *,
    profile: BlockProfile,
) -> BoundaryDetectionResult:
    prev_features = extract_line_features(prev_line, page_width=profile.page_width)
    current_features = extract_line_features(current_line, page_width=profile.page_width)

    events: list[BoundaryEvent] = []
    suppressed_reasons: list[str] = []

    # 1. Vertical discontinuity
    y_gap = current_features.y0 - prev_features.y1
    y_gap_threshold = max(8.0, profile.y_gap_median * 2.2, profile.line_height_median * 1.6)
    if y_gap > y_gap_threshold:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_Y_GAP,
                confidence=0.92,
                family=BoundaryFamily.VERTICAL,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "y_gap": round(y_gap, 4),
                    "threshold": round(y_gap_threshold, 4),
                },
            )
        )

    # 2. Typography discontinuity
    font_events: list[str] = []
    if prev_features.dominant_font and current_features.dominant_font and prev_features.dominant_font != current_features.dominant_font:
        font_events.append("font_family_shift")
    if abs(current_features.median_font_size - prev_features.median_font_size) >= 1.25:
        font_events.append("font_size_shift")
    if abs(current_features.bold_ratio - prev_features.bold_ratio) >= 0.6:
        font_events.append("bold_shift")
    if font_events:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_FONT_SHIFT,
                confidence=0.78,
                family=BoundaryFamily.TYPOGRAPHY,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "font_events": font_events,
                    "previous_font": prev_features.dominant_font,
                    "current_font": current_features.dominant_font,
                    "previous_size": round(prev_features.median_font_size, 3),
                    "current_size": round(current_features.median_font_size, 3),
                },
            )
        )

    # 3. Horizontal reset and column shift
    x_reset_delta = abs(current_features.x0 - prev_features.x0)
    x_reset_threshold = max(24.0, profile.page_width * 0.08)
    if x_reset_delta >= x_reset_threshold:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_X_RESET,
                confidence=0.82,
                family=BoundaryFamily.HORIZONTAL,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "x_reset_delta": round(x_reset_delta, 4),
                    "threshold": round(x_reset_threshold, 4),
                },
            )
        )

    indent_threshold = max(12.0, profile.page_width * 0.04)
    indent_delta = current_features.x0 - prev_features.x0
    if abs(indent_delta) >= indent_threshold:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_INDENT_CHANGE,
                confidence=0.72,
                family=BoundaryFamily.STRUCTURE,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "indent_delta": round(indent_delta, 4),
                    "threshold": round(indent_threshold, 4),
                },
            )
        )

    if prev_features.alignment != current_features.alignment:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_ALIGNMENT_SHIFT,
                confidence=0.7,
                family=BoundaryFamily.HORIZONTAL,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "previous_alignment": prev_features.alignment,
                    "current_alignment": current_features.alignment,
                },
            )
        )

    if x_reset_delta >= max(profile.page_width * 0.3, 120.0):
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_COLUMN_BREAK,
                confidence=0.95,
                family=BoundaryFamily.HORIZONTAL,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "x_reset_delta": round(x_reset_delta, 4),
                    "page_width": round(profile.page_width, 4),
                },
            )
        )

    # 4. Heading-like transition
    uppercase_spike = (current_features.uppercase_ratio - prev_features.uppercase_ratio) >= 0.45
    heading_like = (
        current_features.token_count <= 6
        and current_features.uppercase_ratio >= 0.75
        and not current_features.has_terminal_punctuation
    )
    prev_heading_like = (
        prev_features.token_count <= 6
        and prev_features.uppercase_ratio >= 0.75
        and not prev_features.has_terminal_punctuation
    )
    if current_features.heading_alias_match or (heading_like and uppercase_spike):
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_UPPERCASE_HEADING,
                confidence=0.84,
                family=BoundaryFamily.HEADING,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "uppercase_ratio": round(current_features.uppercase_ratio, 4),
                    "uppercase_spike": uppercase_spike,
                    "token_count": current_features.token_count,
                    "heading_alias_match": current_features.heading_alias_match,
                },
            )
        )
    elif prev_features.heading_alias_match or prev_heading_like:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_UPPERCASE_HEADING,
                confidence=0.84,
                family=BoundaryFamily.HEADING,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "transition_direction": "heading_to_body",
                    "previous_heading_alias_match": prev_features.heading_alias_match,
                    "previous_uppercase_ratio": round(prev_features.uppercase_ratio, 4),
                    "current_uppercase_ratio": round(current_features.uppercase_ratio, 4),
                    "current_token_count": current_features.token_count,
                },
            )
        )

    # 5. Structural formatting shifts
    if current_features.is_bullet != prev_features.is_bullet:
        events.append(
            BoundaryEvent(
                event_type=BoundaryEventType.BOUNDARY_BULLET_SEQUENCE,
                confidence=0.75,
                family=BoundaryFamily.STRUCTURE,
                source_line_ids=[prev_features.line_id, current_features.line_id],
                metadata={
                    "previous_is_bullet": prev_features.is_bullet,
                    "current_is_bullet": current_features.is_bullet,
                },
            )
        )

    should_split, reason, suppressed = decide_fragment_split(
        prev_features=prev_features,
        current_features=current_features,
        events=events,
    )
    suppressed_reasons.extend(suppressed)
    return BoundaryDetectionResult(events=events, should_split=should_split, split_reason=reason, suppressed_reasons=suppressed_reasons)


def decide_fragment_split(
    *,
    prev_features: LineFeatures,
    current_features: LineFeatures,
    events: list[BoundaryEvent],
) -> tuple[bool, str, list[str]]:
    if not events:
        return False, "NO_BOUNDARY_EVENTS", ["NO_BOUNDARY_EVENTS"]

    suppressed_reasons: list[str] = []
    heading_anchor_override = (
        (current_features.heading_alias_match or prev_features.heading_alias_match)
        and current_features.token_count <= 4
        and current_features.uppercase_ratio >= 0.6
        and not current_features.contact_like
    )

    if not heading_anchor_override and (
        prev_features.contact_like
        or current_features.contact_like
        or prev_features.contact_label_like
        or current_features.contact_label_like
    ):
        return False, "CONTACT_LINE_SUPPRESSED", ["CONTACT_LINE_SUPPRESSED"]

    if prev_features.is_bullet and current_features.is_bullet:
        if prev_features.alignment == current_features.alignment and abs(current_features.x0 - prev_features.x0) <= max(10.0, profile_relative_indent(prev_features.x0, current_features.x0)):
            return False, "CONTINUOUS_BULLET_SEQUENCE_SUPPRESSED", ["CONTINUOUS_BULLET_SEQUENCE_SUPPRESSED"]
        suppressed_reasons.append("BULLET_TRANSITION_REQUIRES_STRONGER_ALIGNMENT")

    event_types = {event.event_type for event in events}
    if BoundaryEventType.BOUNDARY_UPPERCASE_HEADING in event_types:
        if (current_features.heading_alias_match or prev_features.heading_alias_match) and not current_features.contact_like:
            return True, "HEADING_ANCHOR_SPLIT", suppressed_reasons

    if heading_anchor_override:
        if BoundaryEventType.BOUNDARY_UPPERCASE_HEADING in event_types:
            return True, "HEADING_ANCHOR_OVERRIDE", suppressed_reasons

    if BoundaryEventType.BOUNDARY_COLUMN_BREAK in event_types:
        # Even hard column breaks are suppressed inside contact lines and bullet runs.
        return True, "COLUMN_BREAK_HARD_SPLIT", []

    families = {event.family for event in events}
    structural_types = {
        BoundaryEventType.BOUNDARY_Y_GAP,
        BoundaryEventType.BOUNDARY_X_RESET,
        BoundaryEventType.BOUNDARY_INDENT_CHANGE,
        BoundaryEventType.BOUNDARY_ALIGNMENT_SHIFT,
        BoundaryEventType.BOUNDARY_COLUMN_BREAK,
    }
    semantic_types = {
        BoundaryEventType.BOUNDARY_FONT_SHIFT,
        BoundaryEventType.BOUNDARY_UPPERCASE_HEADING,
        BoundaryEventType.BOUNDARY_BULLET_SEQUENCE,
    }

    structural_count = len([event for event in events if event.event_type in structural_types])
    semantic_count = len([event for event in events if event.event_type in semantic_types])

    # Deterministic split rule: require multiple independent event families and at least one semantic boundary.
    strong_event_count = sum(1 for event in events if event.confidence >= 0.78)
    if len(families) >= 2 and structural_count >= 1 and semantic_count >= 1 and strong_event_count >= 2:
        return True, "MULTI_EVENT_ALIGNMENT", suppressed_reasons

    # Secondary deterministic rule for strong spacing + reset boundaries.
    if (
        BoundaryEventType.BOUNDARY_Y_GAP in event_types
        and BoundaryEventType.BOUNDARY_X_RESET in event_types
        and strong_event_count >= 2
    ):
        return True, "Y_GAP_AND_X_RESET", suppressed_reasons

    suppressed_reasons.append("INSUFFICIENT_INDEPENDENT_EVENTS")
    return False, "INSUFFICIENT_INDEPENDENT_EVENTS", suppressed_reasons


def profile_relative_indent(prev_x0: float, current_x0: float) -> float:
    return abs(current_x0 - prev_x0)


def normalize_heading_text(text: str) -> str:
    compact = re.sub(r"\s+", " ", (text or "").strip().lower())
    compact = re.sub(r"[^a-z0-9\s]", "", compact)
    return compact.strip()


def _line_alignment(x0: float, x1: float, page_width: float) -> str:
    if page_width <= 0:
        return "unknown"
    center = (x0 + x1) / 2
    if center < page_width * 0.35:
        return "left"
    if center > page_width * 0.65:
        return "right"
    return "center"


def _is_bold_span(font_name: str | None, flags: int | None) -> bool:
    if font_name and "bold" in font_name.lower():
        return True
    if flags is None:
        return False
    return bool(flags & (1 << 4))
