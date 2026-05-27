"""
Role candidate detection engines.

Detects ORGANIZATION, ROLE_TITLE, DATE_RANGE, BULLET, and SECTION_HEADING
roles in document blocks using deterministic pattern matching and typography signals.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from backend.core.entries.models import RoleCandidate, RoleType

if TYPE_CHECKING:
    from backend.models.entities import Block


# ============================================================================
# TYPOGRAPHY HELPERS
# ============================================================================

def get_block_font_size(block: Block) -> float | None:
    """Extract maximum font size from block's spans."""
    if not block.lines:
        return None
    
    font_sizes = []
    for line in block.lines:
        for span in line.spans:
            if span.font_size is not None:
                font_sizes.append(span.font_size)
    
    return max(font_sizes) if font_sizes else None


def get_context_avg_font_size(context_blocks: list[Block]) -> float:
    """Get average font size from context blocks."""
    font_sizes = []
    for block in context_blocks:
        fs = get_block_font_size(block)
        if fs is not None:
            font_sizes.append(fs)
    
    return sum(font_sizes) / len(font_sizes) if font_sizes else 12.0


def is_block_bold(block: Block) -> bool:
    """Check if block contains bold text (from font_name)."""
    if not block.lines:
        return False
    
    for line in block.lines:
        for span in line.spans:
            if span.font_name and "bold" in span.font_name.lower():
                return True
    
    return False


# ============================================================================
# ORGANIZATION DETECTION
# ============================================================================

ORGANIZATION_KEYWORDS = {
    # Tech companies
    "google", "microsoft", "apple", "amazon", "meta", "netflix", "tesla",
    "uber", "airbnb", "twitter", "slack", "figma", "stripe", "dropbox",
    "linkedin", "github", "gitlab", "atlassian", "jira",
    
    # Educational institutions
    "harvard", "yale", "stanford", "mit", "carnegie mellon", "berkeley",
    "princeton", "penn", "cornell", "caltech", "northwestern", "duke",
    "johns hopkins", "nyu", "chicago", "michigan", "cambridge", "oxford",
}

ORG_SUFFIX_PATTERN = r"\b(Inc|LLC|Corp|Ltd|Company|Corporation|Institute)\b"


def detect_organization(block: Block, context_blocks: list[Block]) -> RoleCandidate | None:
    """
    Detect if block contains organization name.
    
    Signals:
    - Exact keyword match in organization list
    - Generic org suffix (Inc, LLC, Corp, Ltd)
    """
    text = block.text.lower().strip()
    
    if not text or len(text) > 100:
        return None
    
    # Signal 1: Exact keyword match
    for keyword in ORGANIZATION_KEYWORDS:
        if keyword in text:
            lex_score = 1.0 if len(text.split()) <= 3 else 0.85
            typo_score = org_typography_score(block, context_blocks)
            conf = 0.3 * lex_score + 0.2 * typo_score + 0.5
            
            return RoleCandidate(
                role_type=RoleType.ORGANIZATION,
                text=keyword,
                block_id=block.block_id,
                confidence=min(1.0, conf),
                confidence_reason=f"exact_keyword_match: {keyword}",
                lexical_score=lex_score,
                typography_score=typo_score,
                contextual_score=0.0,
                reasoning_signals=["exact_keyword_match"],
            )
    
    # Signal 2: Generic org suffix
    if re.search(ORG_SUFFIX_PATTERN, block.text, re.IGNORECASE):
        return RoleCandidate(
            role_type=RoleType.ORGANIZATION,
            text=text[:50],
            block_id=block.block_id,
            confidence=0.5,
            confidence_reason="org_suffix_detected",
            lexical_score=0.5,
            typography_score=0.0,
            contextual_score=0.0,
            reasoning_signals=["org_suffix_detected"],
        )
    
    return None


def org_typography_score(block: Block, context_blocks: list[Block]) -> float:
    """
    Score typography signals for organization.
    
    Organizations are usually DE-EMPHASIZED (smaller font, regular weight).
    Higher score if font is smaller than context.
    """
    block_size = get_block_font_size(block)
    if block_size is None:
        return 0.5
    
    avg_size = get_context_avg_font_size(context_blocks)
    
    # Org is smaller → likely metadata, good
    if block_size < avg_size * 0.9:
        return 0.8
    # Org is normal size
    elif block_size <= avg_size * 1.1:
        return 0.65
    # Org is larger → might be heading, not org
    else:
        return 0.3


# ============================================================================
# ROLE_TITLE DETECTION
# ============================================================================

SENIORITY_KEYWORDS = {
    # Level
    "senior", "principal", "lead", "staff", "manager", "director",
    "vp", "vice president", "c-level", "cto", "ceo", "cfo", "coo",
    "junior", "associate", "entry-level", "intern",
    
    # Domain
    "engineer", "developer", "architect", "designer", "analyst",
    "scientist", "researcher", "consultant",
    
    # Degree
    "bachelor", "master", "phd", "doctorate", "diploma", "certification",
    "b.e.", "b.tech", "m.tech", "b.s.", "m.s.", "b.a.", "m.a.", "ph.d.",
    "mba", "bsc", "msc", "bcom", "mcom", "bba",
}


def detect_role_title(block: Block, context_blocks: list[Block]) -> RoleCandidate | None:
    """
    Detect if block contains role/job title.
    
    Signals:
    - Seniority keywords
    - Title case + short text
    - Typography emphasis
    """
    text = block.text.lower().strip()
    
    if not text or len(text) > 100:
        return None
    
    # Signal 1: Seniority keywords
    matching_keywords = [k for k in SENIORITY_KEYWORDS if k in text]
    
    if matching_keywords:
        lex_score = min(1.0, 0.7 + 0.1 * len(matching_keywords))
        typo_score = title_typography_score(block, context_blocks)
        conf = 0.4 * lex_score + 0.3 * typo_score + 0.3
        
        return RoleCandidate(
            role_type=RoleType.ROLE_TITLE,
            text=block.text[:60],
            block_id=block.block_id,
            confidence=min(1.0, conf),
            confidence_reason=f"seniority_keywords: {', '.join(matching_keywords[:2])}",
            lexical_score=lex_score,
            typography_score=typo_score,
            contextual_score=0.0,
            reasoning_signals=["seniority_keywords"],
        )
    
    # Signal 2: Title case + short text
    if is_title_case(block.text) and len(block.text.split()) <= 5:
        typo_score = title_typography_score(block, context_blocks)
        conf = 0.3 + 0.7 * typo_score
        
        return RoleCandidate(
            role_type=RoleType.ROLE_TITLE,
            text=block.text[:60],
            block_id=block.block_id,
            confidence=min(1.0, conf),
            confidence_reason="title_case_short_text",
            lexical_score=0.0,
            typography_score=typo_score,
            contextual_score=0.0,
            reasoning_signals=["title_case_heuristic"],
        )
    
    return None


def title_typography_score(block: Block, context_blocks: list[Block]) -> float:
    """
    Score typography signals for role title.
    
    Titles are EMPHASIZED (larger font, bold, possibly colored).
    """
    block_size = get_block_font_size(block)
    if block_size is None:
        return 0.5
    
    avg_size = get_context_avg_font_size(context_blocks)
    
    score = 0.0
    
    # Font size signal
    if block_size > avg_size * 1.3:
        score += 0.4
    elif block_size > avg_size * 1.1:
        score += 0.25
    elif block_size > avg_size:
        score += 0.1
    
    # Bold signal
    if is_block_bold(block):
        score += 0.3
    
    return min(1.0, score)


def is_title_case(text: str) -> bool:
    """Check if text is in title case (most words capitalized)."""
    # Reject strings with commas (likely lists of skills or locations)
    if "," in text:
        return False
    # Reject common email/url punctuation
    if "@" in text or "http" in text or "www." in text:
        return False
    
    words = text.split()
    if len(words) < 2:
        return False
    
    capitalized = sum(1 for w in words if w and w[0].isupper())
    return capitalized / len(words) >= 0.6


# ============================================================================
# DATE_RANGE DETECTION
# ============================================================================

DATE_PATTERNS = [
    (r"\d{4}\s*[-–]\s*\d{4}", "year_range"),                          # 2020 - 2023
    (r"\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}", "month_year_range"),   # 1/2020 - 3/2023
    (r"(present|current|ongoing)", "current_keyword"),                # Present, Current, Ongoing
]


def detect_date_range(block: Block) -> RoleCandidate | None:
    """
    Detect if block contains date range.
    
    Uses regex patterns with very high confidence.
    """
    text = block.text.strip()
    
    if not text or len(text) > 100:
        return None
    
    # Try each pattern in order
    for pattern, pattern_type in DATE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            # Regex matches have high confidence
            if pattern_type == "current_keyword":
                confidence = 0.85
            else:
                confidence = 0.95
            
            return RoleCandidate(
                role_type=RoleType.DATE_RANGE,
                text=text,
                block_id=block.block_id,
                confidence=confidence,
                confidence_reason=f"regex_match: {pattern_type}",
                lexical_score=1.0 if confidence >= 0.95 else 0.85,
                typography_score=0.0,
                contextual_score=0.0,
                reasoning_signals=["date_regex_match"],
            )
    
    # Single year has low confidence (ambiguous)
    if re.match(r"^\d{4}$", text.strip()):
        return RoleCandidate(
            role_type=RoleType.DATE_RANGE,
            text=text,
            block_id=block.block_id,
            confidence=0.7,
            confidence_reason="single_year_ambiguous",
            lexical_score=0.7,
            typography_score=0.0,
            contextual_score=0.0,
            reasoning_signals=["date_regex_match"],
            ambiguity_markers=["SINGLE_YEAR_AMBIGUOUS"],
        )
    
    return None


# ============================================================================
# BULLET DETECTION
# ============================================================================

BULLET_MARKERS = {"•", "-", "*", "→", "→"}
BULLET_PATTERN = r"^[\•\-\*→]\s"
NUMBERED_PATTERN = r"^\d+\.\s"


def detect_bullet(block: Block) -> RoleCandidate | None:
    """
    Detect if block is a bullet point.
    
    Signals:
    - Bullet marker (•, -, *, →)
    - Numbered bullet (1. 2. etc.)
    """
    text = block.text.strip()
    
    if not text or len(text) > 500:
        return None
    
    # Signal 1: Bullet marker
    if re.match(BULLET_PATTERN, text):
        return RoleCandidate(
            role_type=RoleType.BULLET,
            text=text[:100],
            block_id=block.block_id,
            confidence=0.9,
            confidence_reason="bullet_marker_detected",
            lexical_score=0.9,
            typography_score=0.0,
            contextual_score=0.0,
            reasoning_signals=["bullet_marker"],
        )
    
    # Signal 2: Numbered bullet
    if re.match(NUMBERED_PATTERN, text):
        return RoleCandidate(
            role_type=RoleType.BULLET,
            text=text[:100],
            block_id=block.block_id,
            confidence=0.9,
            confidence_reason="numbered_bullet_detected",
            lexical_score=0.9,
            typography_score=0.0,
            contextual_score=0.0,
            reasoning_signals=["numbered_bullet"],
        )
    
    return None


# ============================================================================
# SECTION_HEADING DETECTION
# ============================================================================

SECTION_KEYWORDS = {
    "experience", "employment", "work experience", "career",
    "education", "academic", "qualifications",
    "skills", "technical skills", "competencies",
    "projects", "portfolio",
    "awards", "achievements", "honors",
    "certification", "certifications",
    # New additions for robust coverage
    "personal details", "personal info", "personal information", "about me",
    "profile", "summary", "career objective", "objective", "professional summary",
    "contact", "contact details", "contact information", "hobbies", "interests",
    "languages", "activities", "extracurricular", "extracurricular activities",
    "publications", "references", "internships", "courses", "training",
    "declarations", "declaration", "key skills", "professional experience",
    "work history", "employment history", "academic profile", "educational profile",
}


def detect_section_heading(block: Block) -> RoleCandidate | None:
    """
    Detect if block is a section heading.
    
    Signals:
    - Matches known section keywords
    - Short text + emphasized typography
    """
    text = block.text.lower().strip()
    
    if not text or len(text) > 50:
        return None
    
    # Signal 1: Exact section keyword match
    for keyword in SECTION_KEYWORDS:
        if keyword in text:
            return RoleCandidate(
                role_type=RoleType.SECTION_HEADING,
                text=text,
                block_id=block.block_id,
                confidence=0.95,
                confidence_reason=f"section_keyword_match: {keyword}",
                lexical_score=1.0,
                typography_score=0.0,
                contextual_score=0.0,
                reasoning_signals=["section_keyword_match"],
            )
    
    return None


# ============================================================================
# ASSEMBLY
# ============================================================================

def assemble_role_candidates(blocks: list[Block]) -> list[RoleCandidate]:
    """
    Assemble role candidates from blocks.
    
    Tries detectors in priority order:
    1. Section heading (highest priority)
    2. Date range
    3. Bullet (before title to avoid mislabeling)
    4. Organization
    5. Role title (lowest priority)
    
    Returns one role per block (Phase 1 constraint).
    """
    candidates = []
    
    for i, block in enumerate(blocks):
        # Get context (surrounding blocks)
        context_blocks = [b for j, b in enumerate(blocks) if j != i]
        
        # Try detectors in priority order
        role = None
        
        # 1. Try section heading
        role = detect_section_heading(block)
        if role:
            candidates.append(role)
            continue
        
        # 2. Try date
        role = detect_date_range(block)
        if role:
            candidates.append(role)
            continue
        
        # 3. Try bullet (before title to catch bullets with role keywords)
        role = detect_bullet(block)
        if role:
            candidates.append(role)
            continue
        
        # 4. Try organization
        role = detect_organization(block, context_blocks)
        if role:
            candidates.append(role)
            continue
        
        # 5. Try role title
        role = detect_role_title(block, context_blocks)
        if role:
            candidates.append(role)
            continue
    
    return candidates
