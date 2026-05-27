# PHASE 1: ENTRY-LEVEL STRUCTURAL ASSEMBLY

**Status**: Implementation Phase  
**Timeline**: 3 weeks (Week 1-3)  
**Scope**: Introduce bounded entry-level reconstruction layer  
**Architecture**: Deterministic extraction + probabilistic local inference + bounded assembly

---

# 1. PHASE OBJECTIVE

## Current State
The parser currently understands **semantic regions**:
- PDF extraction (deterministic)
- Coordinate recovery (multi-space transformation)
- Reading-order approximation
- Layout grouping (blocks → regions)
- Section detection (HeadingCandidateEngine + confidence scoring)

**What it outputs**: Sections with merged content blobs.

```
Resume
├── Section: Experience
│     └── [All experience content merged into single region]
└── Section: Education
      └── [All education content merged into single region]
```

**Problem**: Cannot distinguish individual jobs, degrees, or projects within a section.

---

## Target State
The parser must understand **hierarchical entry structure**:

```
Resume
├── Section: Experience
│     ├── Entry: Senior Engineer @ Google (2020-2023)
│     │     ├── ORGANIZATION: Google
│     │     ├── ROLE_TITLE: Senior Software Engineer
│     │     ├── DATE_RANGE: 2020-2023
│     │     └── BULLETS: [Led team..., Improved...]
│     ├── Entry: Engineer @ Microsoft (2018-2020)
│     │     └── ...
│     └── Entry: Intern @ Amazon (2017-2018)
│           └── ...
└── Section: Education
      ├── Entry: B.S. CS @ CMU (2018)
      │     ├── ORGANIZATION: Carnegie Mellon University
      │     ├── DEGREE_TYPE: B.S. Computer Science
      │     └── DATE_RANGE: 2018
      └── Entry: A.S. @ Community College (2016)
            └── ...
```

---

## Why This Phase

### Current Bottlenecks

1. **Region inflation**: Section grouping merges unrelated blocks
   - "Education: B.S. CS" merged with "GPA: 3.8" merged with "Honors: Phi Beta Kappa"
   - No way to segment into distinct entries

2. **No semantic ownership**: Blocks don't know which entry they belong to
   - Can't highlight individual jobs
   - Can't extract role-specific metadata
   - Can't build entry-level statistics

3. **Continuation too permissive**: Blocks group if they pass weak continuity checks
   - Title + adjacent text in different role → merged
   - Different companies under same section → merged
   - No local coherence verification

4. **Frontend can't interact at entry level**
   - Only section-level overlays
   - No click-to-focus entry
   - No entry inspector

### Architectural Step

This phase **introduces bounded local structural reconstruction**:

- NOT global optimization
- NOT recursive inference
- NOT ontology systems
- Instead: evidence extraction + local inference + confidence-aware assembly

**Key principle**: Entries emerge from *local* evidence (titles, dates, organization), not from *global* semantic theory.

---

## Success Criteria

### Phase 1 Completion (Week 3)

| Metric | Target | Validation |
|--------|--------|-----------|
| Entry boundary F1-score | ≥ 0.65 | 10 hand-annotated resumes |
| Section regression | ≤ 0.02 F1-delta | Regression test suite |
| Role extraction coverage | ≥ 40% | Manually spot-check entries |
| Zero ambiguity hiding | 100% | All conflicts marked explicitly |
| Code reviews passed | 100% | Architecture + code review |
| Test coverage | ≥ 80% | pytest coverage report |

---

---

# 2. ROLE CANDIDATE SYSTEM

## Role Types (Phase 1)

Focus ONLY on 5 core roles:

```
ORGANIZATION       # Company name, school name, etc.
ROLE_TITLE         # Job title, degree type, project name
DATE_RANGE         # Employment dates, graduation dates
BULLET             # Achievement items
SECTION_HEADING    # Section dividers (structure info)
```

**Why these 5?**
- ORGANIZATION + ROLE_TITLE + DATE_RANGE = entry anchor
- BULLET = entry content
- SECTION_HEADING = structure boundary (helps avoid cross-section entries)

---

## RoleCandidate Model

```python
@dataclass
class RoleCandidate:
    """Detected role instance within a block."""
    role_id: str                          # Unique ID
    role_type: str                        # ORGANIZATION | ROLE_TITLE | DATE_RANGE | BULLET | SECTION_HEADING
    
    # Content
    text: str                             # Raw text (what was detected)
    block_id: str                         # Which block contains this role
    
    # Scoring
    confidence: float                     # 0.0-1.0 confidence
    confidence_reason: str                # WHY confident (e.g., "matched_org_keyword")
    
    # Evidence
    typography_score: float               # 0.0-1.0 (font size, bold, etc.)
    lexical_score: float                  # 0.0-1.0 (keyword match, pattern match)
    contextual_score: float               # 0.0-1.0 (nearby high-confidence roles boost)
    
    # Traceability
    reasoning_signals: list[str]          # Why detected ("bold_flag", "date_pattern_match", etc.)
    evidence_references: list[str]        # IDs of supporting evidence
    
    # Ambiguity
    ambiguity_markers: list[str]          # Warnings ("PARTIAL_ORG_NAME", "UNCLEAR_DATE", etc.)
```

---

## 2.1 ORGANIZATION Detection

### Detection Logic

**Organization blocks contain company/school names:**

```python
# Pseudo-code
def detect_organization(block: Block) -> Optional[RoleCandidate]:
    """Detect if block contains organization name."""
    
    text = block.text.lower().strip()
    
    # Signal 1: Exact keyword match
    ORGANIZATION_KEYWORDS = {
        "google", "microsoft", "apple", "amazon", "meta", "netflix", "tesla",
        "harvard", "yale", "stanford", "mit", "carnegie mellon", "berkeley",
        "harvard medical school", "johns hopkins",
        # ... 50+ org names
    }
    
    for keyword in ORGANIZATION_KEYWORDS:
        if keyword in text:
            lex_score = 1.0 if len(text.split()) <= 3 else 0.85
            typo_score = 0.7  # Orgs often de-emphasized
            conf = 0.3 * lex_score + 0.2 * typo_score + 0.5  # Base score
            
            return RoleCandidate(
                role_type="ORGANIZATION",
                text=keyword,
                confidence=conf,
                lexical_score=lex_score,
                typography_score=typo_score,
                reasoning_signals=["exact_keyword_match"],
            )
    
    # Signal 2: Generic org suffix (Inc, LLC, Corp, Ltd)
    ORG_SUFFIX_PATTERN = r"\b(Inc|LLC|Corp|Ltd|Company|Corporation|Institute)\b"
    if re.search(ORG_SUFFIX_PATTERN, text):
        conf = 0.5  # Lower confidence for generic suffix
        return RoleCandidate(
            role_type="ORGANIZATION",
            text=text[:50],  # Truncate long org names
            confidence=conf,
            reasoning_signals=["org_suffix_detected"],
        )
    
    # Signal 3: Capitalization + length heuristic
    # (Skip for Phase 1, add in Phase 2 if false negatives high)
    
    return None
```

### Confidence Scoring

```python
# ORGANIZATION confidence formula
confidence = (
    0.3 * lexical_score +        # Keyword match quality
    0.2 * typography_score +      # Font signals
    0.2 * contextual_score +      # Nearby roles boost
    0.3 * base_score              # Pattern quality
)
```

### Typography Signals

Organizations are usually **de-emphasized** (smaller font, regular weight):

```python
# Less confident if org is LARGER than surrounding text
# More confident if org is SMALLER than surrounding text

def org_typography_score(org_block, context_blocks):
    avg_size = mean([b.font_size for b in context_blocks])
    
    if org_block.font_size > avg_size * 1.1:
        # Org is larger → might be heading, not org
        return 0.5
    elif org_block.font_size < avg_size * 0.9:
        # Org is smaller → likely metadata
        return 0.8
    else:
        # Org is normal size
        return 0.65
    
    # Org in bold → confidence +0.15
    if org_block.is_bold:
        return min(1.0, typo_score + 0.15)
    
    return typo_score
```

### Lexical Signals

```python
# Exact match → 1.0
# Partial match (first 3 words) → 0.85
# Suffix match (Inc, LLC) → 0.5

def org_lexical_score(text, org_keywords):
    text_lower = text.lower().strip()
    
    for keyword in org_keywords:
        if keyword == text_lower:
            return 1.0  # Exact match
        
        if keyword in text_lower:
            ratio = len(keyword) / len(text_lower)
            return 0.85 if ratio > 0.6 else 0.65
    
    # Generic suffix match
    if re.search(r"\b(Inc|LLC|Corp|Ltd)\b", text):
        return 0.5
    
    return 0.0
```

### Local Context Influence

```python
# If nearby block is high-confidence ROLE_TITLE
# then organization confidence +0.1

def boost_from_context(org_candidate, nearby_roles):
    boost = 0.0
    
    for role in nearby_roles:
        if role.role_type == "ROLE_TITLE" and role.confidence > 0.7:
            # Job title nearby → org is likely
            distance_decay = 0.85 ** (role.distance_points / 50)
            boost = max(boost, 0.15 * distance_decay)
    
    org_candidate.contextual_score = boost
    return org_candidate
```

### Ambiguity Handling

```python
# AMBIGUITY_MARKERS for organizations:

# FULL_NAME_UNCLEAR: "Google" vs "Google Inc." vs "Google LLC"
if len(org_keywords_containing_text) > 1:
    ambiguity_markers.append("MULTIPLE_ORG_MATCHES")

# ORG_STARTS_SENTENCE: Could be coincidental
if is_sentence_start(org_block):
    ambiguity_markers.append("ORG_AT_SENTENCE_START")

# ORG_OVERLAPS_WITH_TITLE: "Senior" is both adjective and could be org
# (Skip for Phase 1)
```

---

## 2.2 ROLE_TITLE Detection

### Detection Logic

```python
def detect_role_title(block: Block) -> Optional[RoleCandidate]:
    """Detect if block contains role/job title."""
    
    text = block.text.lower().strip()
    
    # Signal 1: Seniority keywords
    SENIORITY_KEYWORDS = {
        "senior", "principal", "lead", "staff", "manager", 
        "director", "vp", "vice president", "cto", "ceo",
        "junior", "associate", "engineer", "developer", "architect",
    }
    
    seniority_matches = [k for k in SENIORITY_KEYWORDS if k in text]
    
    if seniority_matches:
        lex_score = min(1.0, 0.7 + 0.1 * len(seniority_matches))
        typo_score = title_typography_score(block)  # Usually emphasized
        conf = 0.4 * lex_score + 0.3 * typo_score + 0.3  # Base
        
        return RoleCandidate(
            role_type="ROLE_TITLE",
            text=text[:60],
            confidence=conf,
            lexical_score=lex_score,
            typography_score=typo_score,
            reasoning_signals=["seniority_keywords"],
        )
    
    # Signal 2: Title case + short text (good heuristic)
    if is_title_case(block.text) and len(block.text.split()) <= 5:
        typo_score = 0.7  # Titles often emphasized
        conf = 0.3 + 0.7 * typo_score
        
        return RoleCandidate(
            role_type="ROLE_TITLE",
            text=block.text[:60],
            confidence=conf,
            typography_score=typo_score,
            reasoning_signals=["title_case_heuristic"],
        )
    
    return None
```

### Typography Signals

Titles are **emphasized** (larger font, bold, possibly different color):

```python
def title_typography_score(title_block, context_blocks):
    avg_size = mean([b.font_size for b in context_blocks])
    
    score = 0.0
    
    # Font size signal
    if title_block.font_size > avg_size * 1.3:
        score += 0.4  # Large font → likely title
    elif title_block.font_size > avg_size * 1.1:
        score += 0.25
    elif title_block.font_size > avg_size:
        score += 0.1
    
    # Bold signal
    if title_block.is_bold:
        score += 0.3
    
    # Color signal (if not black)
    if title_block.color != (0, 0, 0):  # Not black
        score += 0.1
    
    return min(1.0, score)
```

---

## 2.3 DATE_RANGE Detection

### Detection Logic

```python
def detect_date_range(block: Block) -> Optional[RoleCandidate]:
    """Detect if block contains date range."""
    
    text = block.text.strip()
    
    # Pattern 1: YYYY - YYYY (2020 - 2023)
    if re.search(r"\d{4}\s*[-–]\s*\d{4}", text):
        return RoleCandidate(
            role_type="DATE_RANGE",
            text=re.search(r"\d{4}\s*[-–]\s*\d{4}", text).group(0),
            confidence=0.95,  # Very high confidence for regex match
            lexical_score=1.0,
            reasoning_signals=["date_regex_match"],
        )
    
    # Pattern 2: M/YYYY - M/YYYY (1/2020 - 3/2023)
    if re.search(r"\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}", text):
        date_text = re.search(r"\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}", text).group(0)
        return RoleCandidate(
            role_type="DATE_RANGE",
            text=date_text,
            confidence=0.98,
            lexical_score=1.0,
            reasoning_signals=["date_month_regex_match"],
        )
    
    # Pattern 3: "Present" | "Current" | "Ongoing"
    if re.search(r"\b(present|current|ongoing)\b", text, re.IGNORECASE):
        return RoleCandidate(
            role_type="DATE_RANGE",
            text=re.search(r"\b(present|current|ongoing)\b", text, re.IGNORECASE).group(0),
            confidence=0.85,
            lexical_score=0.95,
            reasoning_signals=["current_keyword"],
        )
    
    # Pattern 4: "2023" (single year, likely graduation)
    if re.search(r"\b(20|19)\d{2}\b", text) and len(text.split()) <= 3:
        year = re.search(r"\b(20|19)\d{2}\b", text).group(0)
        return RoleCandidate(
            role_type="DATE_RANGE",
            text=year,
            confidence=0.7,  # Lower confidence (could be part number)
            lexical_score=0.8,
            reasoning_signals=["single_year_heuristic"],
            ambiguity_markers=["SINGLE_YEAR_AMBIGUOUS"],
        )
    
    return None
```

### Confidence Scoring

Dates from **regex patterns have very high confidence** (0.95+). Use sparingly for other signals.

```python
date_confidence = 0.95  # Regex matches are deterministic
```

---

## 2.4 BULLET Detection

### Detection Logic

```python
def detect_bullet(block: Block) -> Optional[RoleCandidate]:
    """Detect if block contains achievement/bullet point."""
    
    text = block.text.strip()
    
    # Signal 1: Bullet marker at start
    BULLET_PATTERNS = [
        r"^[•\-\*→]\s+",          # • - * →
        r"^\d+\.\s+",              # 1. 2. 3.
    ]
    
    for pattern in BULLET_PATTERNS:
        if re.match(pattern, text):
            return RoleCandidate(
                role_type="BULLET",
                text=text,
                confidence=0.9,
                lexical_score=1.0,
                reasoning_signals=["bullet_marker_detected"],
            )
    
    # Signal 2: Hanging indent + short line (heuristic)
    if is_hanging_indented(block) and len(text.split()) <= 20:
        return RoleCandidate(
            role_type="BULLET",
            text=text,
            confidence=0.6,
            reasoning_signals=["hanging_indent_heuristic"],
            ambiguity_markers=["NO_BULLET_MARKER"],
        )
    
    return None
```

---

## 2.5 SECTION_HEADING Detection

### Detection Logic

Section headings are **structure information** used to prevent cross-section entries.

```python
def detect_section_heading(block: Block, section_lexicon: set[str]) -> Optional[RoleCandidate]:
    """Detect if block is a section heading."""
    
    text = block.text.lower().strip()
    
    # Signal: Known section keywords
    SECTION_KEYWORDS = {
        "experience", "employment", "professional experience",
        "education", "academic", "schools",
        "projects", "portfolio",
        "skills", "technical skills",
        "awards", "certifications", "honors",
    }
    
    if text in SECTION_KEYWORDS or text in section_lexicon:
        # Section headings are LARGE + BOLD
        typo_score = block.font_size_relative + (0.3 if block.is_bold else 0)
        
        return RoleCandidate(
            role_type="SECTION_HEADING",
            text=text,
            confidence=0.95,
            typography_score=typo_score,
            reasoning_signals=["section_keyword_match"],
        )
    
    return None
```

---

## 2.6 Role Candidate Assembly

```python
def assemble_role_candidates(blocks: list[Block]) -> list[RoleCandidate]:
    """Extract all role candidates from blocks."""
    
    candidates = []
    
    for block in blocks:
        # Try each detector
        for detector in [
            detect_section_heading,
            detect_date_range,          # Highest precision
            detect_organization,
            detect_role_title,
            detect_bullet,
        ]:
            candidate = detector(block)
            if candidate:
                candidates.append(candidate)
                break  # One role per block (Phase 1)
    
    # Boost candidates based on neighbors
    for i, candidate in enumerate(candidates):
        nearby_roles = [candidates[j] for j in range(max(0, i-3), min(len(candidates), i+3)) if j != i]
        candidate = boost_from_context(candidate, nearby_roles)
    
    return candidates
```

---

---

# 3. ENTRY BOUNDARY DETECTION

## Current Problem

Sections are grouped into large merged regions. We need to detect WHERE entries begin and end within a section.

**Example**:
```
EXPERIENCE (section heading)
Senior Software Engineer              ← Entry 1 START
Google, San Francisco, CA
January 2020 - December 2023
• Led team of 5 engineers
• Improved performance by 40%         ← Entry 1 END
                                      ← SPACING GAP
Software Engineer                     ← Entry 2 START
Microsoft, Seattle, WA
2018 - 2020
• Built distributed system           ← Entry 2 END
```

---

## Entry Boundary Signals

### Signal 1: Title Detection

**Entries typically start with a title** (emphasized text containing job title or degree).

```python
# Characteristics of entry title:
# - Font size > 1.3x average
# - Or: Bold + short text
# - Or: Title case
# - Contains seniority keywords or degree keywords

def is_entry_title(block: Block, context_blocks: list[Block]) -> float:
    """Score how likely block is an entry title."""
    
    score = 0.0
    avg_font_size = mean([b.font_size for b in context_blocks])
    
    # Font size factor
    if block.font_size > avg_font_size * 1.3:
        score += 0.4
    elif block.font_size > avg_font_size * 1.1:
        score += 0.2
    
    # Bold factor
    if block.is_bold:
        score += 0.2
    
    # Title case factor
    if is_title_case(block.text):
        score += 0.2
    
    # Seniority keyword factor
    TITLE_KEYWORDS = {
        "senior", "principal", "lead", "manager", "engineer",
        "bachelor", "master", "phd", "associate",
    }
    if any(kw in block.text.lower() for kw in TITLE_KEYWORDS):
        score += 0.2
    
    # Short text (good heuristic for titles)
    if len(block.text.split()) <= 5:
        score += 0.1
    
    return min(1.0, score)
```

### Signal 2: Spacing Gaps

**Large spacing gaps often indicate entry boundaries.**

```python
# Above entry start: gap > 25 points
# Below entry end: gap > 50 points

def spacing_gap_above(block: Block, previous_block: Block) -> float:
    """Score gap above block."""
    
    gap = block.bbox.top - previous_block.bbox.bottom
    
    # Threshold: 25 points = entry boundary signal
    if gap > 50:
        return 1.0  # Strong boundary signal
    elif gap > 25:
        return 0.8
    elif gap > 10:
        return 0.4
    else:
        return 0.0

def spacing_gap_below(block: Block, next_block: Block) -> float:
    """Score gap below block."""
    
    gap = next_block.bbox.top - block.bbox.bottom
    
    if gap > 50:
        return 1.0  # Strong boundary signal
    elif gap > 25:
        return 0.8
    elif gap > 10:
        return 0.4
    else:
        return 0.0
```

### Signal 3: Metadata Transitions

**Entries often have metadata line**: "Company, Location, DateRange" on separate lines.

```python
# Metadata characteristics:
# - Contains ORGANIZATION + LOCATION + DATE_RANGE
# - Usually smaller font
# - Below title
# - Single line or 2 lines

def is_metadata_line(block: Block, section_roles: list[RoleCandidate]) -> bool:
    """Check if block is typical metadata line."""
    
    roles_in_block = [r for r in section_roles if r.block_id == block.block_id]
    
    org_found = any(r.role_type == "ORGANIZATION" for r in roles_in_block)
    date_found = any(r.role_type == "DATE_RANGE" for r in roles_in_block)
    
    # Metadata line has org + date (usually)
    return org_found and date_found
```

### Signal 4: Typography Shifts

**Major typography changes often mark entry boundaries.**

```python
def typography_shift_score(block: Block, previous_block: Block) -> float:
    """Score magnitude of typography change."""
    
    score = 0.0
    
    # Font size change > 20%
    font_ratio = block.font_size / (previous_block.font_size + 0.1)
    if font_ratio > 1.3 or font_ratio < 0.77:  # >30% change
        score += 0.3
    elif font_ratio > 1.1 or font_ratio < 0.91:  # >10% change
        score += 0.15
    
    # Bold change
    if block.is_bold != previous_block.is_bold:
        score += 0.2
    
    # Color change
    if block.color != previous_block.color:
        score += 0.15
    
    return min(1.0, score)
```

### Signal 5: Bullet Continuity

**Bullets should group together; non-bullet following bullet suggests boundary.**

```python
def bullet_transition_score(block: Block, previous_block: Block, roles: list[RoleCandidate]) -> float:
    """Score bullet to non-bullet transition."""
    
    prev_is_bullet = any(
        r.role_type == "BULLET" and r.block_id == previous_block.block_id 
        for r in roles
    )
    curr_is_bullet = any(
        r.role_type == "BULLET" and r.block_id == block.block_id 
        for r in roles
    )
    
    # Bullet → non-bullet = possible boundary
    if prev_is_bullet and not curr_is_bullet:
        return 0.4  # Weak signal (might be end of bullets)
    
    # Non-bullet → bullet = also possible boundary
    if not prev_is_bullet and curr_is_bullet:
        return 0.3
    
    return 0.0
```

### Signal 6: Indentation Continuity

**Entries should have consistent indentation pattern.**

```python
def indentation_shift_score(block: Block, previous_block: Block) -> float:
    """Score indentation change."""
    
    indent_change = abs(block.x - previous_block.x)
    
    # > 20pt shift = likely boundary
    if indent_change > 20:
        return 0.5
    elif indent_change > 10:
        return 0.2
    
    return 0.0
```

---

## EntryBoundaryCandidate Model

```python
@dataclass
class EntryBoundaryCandidate:
    """Hypothesis of an entry boundary."""
    
    boundary_id: str
    entry_id: str                        # Unique entry ID
    section_id: str
    
    # Boundary location
    start_block_index: int               # First block of entry
    end_block_index: int                 # Last block of entry
    bbox: BoundingBox                    # Computed from blocks
    
    # Confidence
    boundary_confidence: float           # 0.0-1.0
    internal_coherence_score: float      # How coherent is entry internally
    
    # Signals
    signals: dict[str, float]            # {signal_name: strength}
    # Example: {
    #   "title_detected": 0.8,
    #   "spacing_gap_below": 0.9,
    #   "typography_shift": 0.5,
    #   "metadata_present": 0.7,
    # }
    
    # Scoring breakdown
    title_score: float
    spacing_score: float
    typography_score: float
    metadata_score: float
    
    # Ambiguity
    ambiguity_markers: list[str]         # Warnings
    # Examples: ["UNCLEAR_END", "NO_METADATA", "OVERLAPS_WITH_ADJACENT"]
    
    reason_codes: list[str]              # Why detected
    
    # Traceability
    trace_id: str                        # Debug reference
```

---

## Boundary Scoring Formula

```python
def score_entry_boundary(
    start_block_idx: int,
    end_block_idx: int,
    blocks: list[Block],
    roles: list[RoleCandidate],
) -> float:
    """Compute confidence of entry boundary."""
    
    score = 0.0
    
    # Start boundary signals
    start_block = blocks[start_block_idx]
    
    # Is start a title?
    title_score = is_entry_title(start_block, blocks)
    
    # Is there a gap above start?
    if start_block_idx > 0:
        gap_above_score = spacing_gap_above(start_block, blocks[start_block_idx - 1])
    else:
        gap_above_score = 1.0  # Section start = strong boundary
    
    start_score = 0.5 * title_score + 0.5 * gap_above_score
    
    # End boundary signals
    end_block = blocks[end_block_idx]
    
    # Is there a gap below end?
    if end_block_idx < len(blocks) - 1:
        gap_below_score = spacing_gap_below(end_block, blocks[end_block_idx + 1])
    else:
        gap_below_score = 1.0  # Section end = strong boundary
    
    # Is end block last bullet or last metadata line?
    end_is_bullet = any(
        r.role_type == "BULLET" and r.block_id == end_block.block_id 
        for r in roles
    )
    end_is_metadata = is_metadata_line(end_block, roles)
    
    end_score = 0.5 * gap_below_score + 0.25 * end_is_bullet + 0.25 * end_is_metadata
    
    # Internal coherence (blocks should be related)
    entry_blocks = blocks[start_block_idx:end_block_idx+1]
    coherence_score = compute_internal_coherence(entry_blocks, roles)
    
    # Final score
    boundary_confidence = (
        0.35 * start_score +
        0.35 * end_score +
        0.30 * coherence_score
    )
    
    return min(1.0, boundary_confidence)
```

---

## Veto Rules

**Veto rules FORCE a boundary, regardless of other signals.**

```python
def apply_veto_rules(
    start_idx: int,
    end_idx: int,
    blocks: list[Block],
    roles: list[RoleCandidate],
) -> Optional[str]:
    """Return veto reason if boundary should be broken."""
    
    # Veto 1: Section heading crosses boundary
    for i in range(start_idx, end_idx + 1):
        if any(r.role_type == "SECTION_HEADING" and r.block_id == blocks[i].block_id 
               for r in roles):
            if i != start_idx:  # Unless heading is at start (allowed)
                return "SECTION_HEADING_CROSSES_ENTRY"
    
    # Veto 2: Entry too large (> 300 points)
    entry_bbox = union_bbox([blocks[i].bbox for i in range(start_idx, end_idx + 1)])
    if entry_bbox.height > 300:
        return "ENTRY_TOO_LARGE"
    
    # Veto 3: Entry has no title and no metadata
    has_title = any(is_entry_title(blocks[i], blocks) > 0.6 for i in range(start_idx, end_idx + 1))
    has_metadata = any(is_metadata_line(blocks[i], roles) for i in range(start_idx, end_idx + 1))
    if not has_title and not has_metadata:
        return "NO_TITLE_OR_METADATA"
    
    return None  # No veto
```

---

---

# 4. ENTRY ASSEMBLY ENGINE

## Core Responsibility

**EntryAssemblyEngine takes a section and outputs entry boundaries.**

Input: `Section` (region with blocks)  
Output: `list[EntryBoundaryCandidate]`

---

## Algorithm: 5-Phase Assembly

### Phase 1: Find Entry Anchors

**Anchors are high-confidence blocks that likely start entries.**

```python
def find_entry_anchors(blocks: list[Block], roles: list[RoleCandidate]) -> list[int]:
    """Find block indices that likely start entries."""
    
    anchors = []
    
    for i, block in enumerate(blocks):
        # Anchor score
        anchor_score = 0.0
        
        # Is this a title?
        title_score = is_entry_title(block, blocks)
        anchor_score += 0.5 * title_score
        
        # Large spacing gap above?
        if i > 0:
            gap_score = spacing_gap_above(block, blocks[i-1])
            anchor_score += 0.3 * gap_score
        else:
            anchor_score += 0.3  # First block is anchor
        
        # Has organization or date nearby?
        nearby_roles = [r for r in roles if r.block_id == block.block_id or (i > 0 and r.block_id == blocks[i+1].block_id)]
        if any(r.role_type in ["ORGANIZATION", "DATE_RANGE"] for r in nearby_roles):
            anchor_score += 0.2
        
        if anchor_score > 0.5:
            anchors.append(i)
    
    return anchors
```

### Phase 2: Extend from Each Anchor

**For each anchor, extend downward until boundary detected.**

```python
def extend_entry_from_anchor(
    anchor_idx: int,
    blocks: list[Block],
    roles: list[RoleCandidate],
    max_height: float = 300.0,
) -> tuple[int, int]:  # (start_idx, end_idx)
    """Extend entry from anchor until boundary."""
    
    start_idx = anchor_idx
    end_idx = anchor_idx
    
    # Extend downward
    current_height = blocks[anchor_idx].bbox.height
    
    for i in range(anchor_idx + 1, len(blocks)):
        current_height += blocks[i].bbox.height
        
        # Veto 1: Entry too large
        if current_height > max_height:
            break
        
        # Veto 2: Section heading detected
        if any(r.role_type == "SECTION_HEADING" and r.block_id == blocks[i].block_id 
               for r in roles):
            break
        
        # Veto 3: Large spacing gap
        gap = blocks[i].bbox.top - blocks[i-1].bbox.bottom
        if gap > 50:
            # Check if block after gap is title (new entry)
            if is_entry_title(blocks[i], blocks) > 0.6:
                break  # Likely new entry
            elif gap > 75:
                break  # Very large gap = definitely boundary
        
        # Heuristic: Bullet blocks should group together
        # If previous was bullet and current is not (and not metadata), might be boundary
        prev_is_bullet = any(r.role_type == "BULLET" and r.block_id == blocks[i-1].block_id for r in roles)
        curr_is_bullet = any(r.role_type == "BULLET" and r.block_id == blocks[i].block_id for r in roles)
        
        if prev_is_bullet and not curr_is_bullet:
            # End of bullets, might be end of entry
            # But continue if next is metadata
            if not is_metadata_line(blocks[i], roles):
                # Score: continue or stop?
                continuation_score = compute_continuation_score(blocks[i-1], blocks[i], roles)
                if continuation_score < 0.4:
                    break
        
        end_idx = i
    
    return start_idx, end_idx
```

### Phase 3: Resolve Overlapping Entries

**If two entries overlap, choose based on confidence.**

```python
def resolve_overlapping_entries(
    candidates: list[tuple[int, int]],  # (start, end) pairs
    blocks: list[Block],
    roles: list[RoleCandidate],
) -> list[tuple[int, int]]:
    """Remove or merge overlapping entry ranges."""
    
    candidates = sorted(candidates, key=lambda c: c[0])
    
    resolved = []
    i = 0
    
    while i < len(candidates):
        current_start, current_end = candidates[i]
        
        # Check if next candidate overlaps
        if i + 1 < len(candidates):
            next_start, next_end = candidates[i + 1]
            
            if current_end >= next_start:
                # Overlap detected
                # Score both and keep the better one
                current_score = score_entry_boundary(current_start, current_end, blocks, roles)
                next_score = score_entry_boundary(next_start, next_end, blocks, roles)
                
                if current_score > next_score:
                    # Keep current, skip next
                    resolved.append((current_start, current_end))
                    i += 2
                else:
                    # Skip current, process next in next iteration
                    i += 1
                continue
        
        resolved.append((current_start, current_end))
        i += 1
    
    return resolved
```

### Phase 4: Score Each Boundary

**Use scoring formula from earlier.**

```python
def score_all_boundaries(
    candidates: list[tuple[int, int]],
    blocks: list[Block],
    roles: list[RoleCandidate],
) -> list[tuple[int, int, float]]:  # (start, end, confidence)
    """Score each boundary candidate."""
    
    scored = []
    
    for start_idx, end_idx in candidates:
        confidence = score_entry_boundary(start_idx, end_idx, blocks, roles)
        scored.append((start_idx, end_idx, confidence))
    
    return scored
```

### Phase 5: Mark Ambiguities

```python
def detect_entry_ambiguities(
    start_idx: int,
    end_idx: int,
    blocks: list[Block],
    roles: list[RoleCandidate],
    confidence: float,
) -> list[str]:
    """Detect and mark ambiguities."""
    
    ambiguities = []
    
    # Ambiguity: Low confidence boundary
    if confidence < 0.6:
        ambiguities.append("LOW_CONFIDENCE_BOUNDARY")
    
    # Ambiguity: No metadata line
    has_metadata = any(is_metadata_line(blocks[i], roles) for i in range(start_idx, end_idx + 1))
    if not has_metadata:
        ambiguities.append("NO_METADATA_LINE")
    
    # Ambiguity: No title
    has_title = any(is_entry_title(blocks[i], blocks) > 0.6 for i in range(start_idx, end_idx + 1))
    if not has_title:
        ambiguities.append("NO_TITLE")
    
    # Ambiguity: Single block entry (unusual)
    if start_idx == end_idx:
        ambiguities.append("SINGLE_BLOCK_ENTRY")
    
    # Ambiguity: Veto rule fired
    veto_reason = apply_veto_rules(start_idx, end_idx, blocks, roles)
    if veto_reason:
        ambiguities.append(f"VETO_RULE: {veto_reason}")
    
    return ambiguities
```

---

## EntryAssemblyEngine Implementation

```python
class EntryAssemblyEngine:
    """Assembles entries within a section."""
    
    def assemble_entries(
        self,
        section: Section,
        roles: list[RoleCandidate],
        confidence_threshold: float = 0.6,
    ) -> list[EntryBoundaryCandidate]:
        """Main entry point."""
        
        blocks = section.blocks
        
        # Phase 1: Find anchors
        anchors = self.find_entry_anchors(blocks, roles)
        
        if not anchors:
            # No anchors → treat entire section as one entry
            return [self._create_boundary_candidate(
                section_id=section.section_id,
                start_idx=0,
                end_idx=len(blocks) - 1,
                blocks=blocks,
                roles=roles,
                reason="NO_ANCHORS_FOUND",
            )]
        
        # Phase 2: Extend from each anchor
        candidates = []
        for anchor_idx in anchors:
            start, end = self.extend_entry_from_anchor(anchor_idx, blocks, roles)
            candidates.append((start, end))
        
        # Phase 3: Resolve overlaps
        candidates = self.resolve_overlapping_entries(candidates, blocks, roles)
        
        # Phase 4: Score
        scored = self.score_all_boundaries(candidates, blocks, roles)
        
        # Phase 5: Create boundary candidates and mark ambiguities
        boundary_candidates = []
        for start_idx, end_idx, confidence in scored:
            if confidence >= confidence_threshold:
                ambiguities = self.detect_entry_ambiguities(
                    start_idx, end_idx, blocks, roles, confidence
                )
                
                candidate = self._create_boundary_candidate(
                    section_id=section.section_id,
                    start_idx=start_idx,
                    end_idx=end_idx,
                    blocks=blocks,
                    roles=roles,
                    confidence=confidence,
                    ambiguities=ambiguities,
                )
                boundary_candidates.append(candidate)
        
        return boundary_candidates
    
    def _create_boundary_candidate(self, **kwargs) -> EntryBoundaryCandidate:
        """Factory to create boundary candidate."""
        # ... implementation
        pass
```

---

---

# 5. CONTINUATION STABILIZATION

## The Problem

**Continuation is currently too permissive.** Blocks merge if they pass weak continuity checks.

Example of over-merging:
```
Senior Software Engineer              ← Entry 1 Title
Google                                ← Entry 1 Org
Improved performance by 40%           ← Entry 1 Bullet
GPA: 3.8                              ← Entry 2 Metadata (but merged!)
Phi Beta Kappa                        ← Entry 2 Content (but merged!)
```

---

## Stabilization Mechanisms

### Mechanism 1: Continuation Decay

**Confidence decays with distance.**

```python
def continuation_decay(distance_points: float, decay_factor: float = 0.85, scale: float = 50.0) -> float:
    """Compute confidence decay with distance."""
    
    # Decay formula: decay_factor ^ (distance / scale)
    # At distance = 50pt: decay = 0.85
    # At distance = 100pt: decay ≈ 0.72
    # At distance = 150pt: decay ≈ 0.61
    # At distance = 200pt: decay ≈ 0.52
    
    decay = decay_factor ** (distance_points / scale)
    return max(0.0, decay)
```

### Mechanism 2: Veto Rules

**Hard stops for continuation.**

```python
def check_continuation_vetos(block_i: Block, block_next: Block, section_roles: list[RoleCandidate]) -> Optional[str]:
    """Check if continuation should be vetoed (stopped)."""
    
    # Veto 1: Next block is section heading
    if any(r.role_type == "SECTION_HEADING" and r.block_id == block_next.block_id 
           for r in section_roles):
        return "SECTION_HEADING_DETECTED"
    
    # Veto 2: Column boundary (x-position jumps > 50pt)
    if abs(block_next.x - block_i.x) > 50:
        return "COLUMN_BOUNDARY"
    
    # Veto 3: Page boundary (different page)
    if block_next.page_index != block_i.page_index:
        return "PAGE_BOUNDARY"
    
    # Veto 4: Very large spacing gap (> 75pt)
    gap = block_next.bbox.top - block_i.bbox.bottom
    if gap > 75:
        return "LARGE_SPACING_GAP"
    
    return None
```

### Mechanism 3: Penalty Modifiers

**Context-based penalties reduce continuation scores.**

```python
def apply_penalty_modifiers(base_score: float, block_i: Block, block_next: Block) -> tuple[float, list[str]]:
    """Apply penalty modifiers to continuation score."""
    
    penalties = []
    adjusted_score = base_score
    
    # Penalty 1: Metadata transition
    # (metadata blocks often denote entry boundaries)
    if has_metadata_markers(block_i) and not has_metadata_markers(block_next):
        adjusted_score *= 0.6
        penalties.append("METADATA_TRANSITION")
    elif not has_metadata_markers(block_i) and has_metadata_markers(block_next):
        adjusted_score *= 0.6
        penalties.append("METADATA_TRANSITION_REVERSE")
    
    # Penalty 2: Topic shift (low word overlap)
    text_i = block_i.text.lower().split()
    text_next = block_next.text.lower().split()
    
    if len(text_i) > 3 and len(text_next) > 3:
        overlap = len(set(text_i) & set(text_next)) / len(set(text_i) | set(text_next))
        if overlap < 0.15:  # < 15% overlap
            adjusted_score *= 0.5
            penalties.append("TOPIC_SHIFT")
    
    # Penalty 3: Font size increase
    # (usually denotes new entry or section)
    font_ratio = block_next.font_size / (block_i.font_size + 0.1)
    if font_ratio > 1.3:
        adjusted_score *= 0.4
        penalties.append("FONT_SIZE_INCREASE")
    
    # Penalty 4: Indentation change
    indent_change = abs(block_next.x - block_i.x)
    if indent_change > 20:
        adjusted_score *= 0.7
        penalties.append("INDENTATION_CHANGE")
    
    # Penalty 5: Bold flag change (title emphasis)
    if block_i.is_bold != block_next.is_bold:
        adjusted_score *= 0.8
        penalties.append("BOLD_FLAG_CHANGE")
    
    return adjusted_score, penalties
```

---

## ContinuationStabilizer Class

```python
class ContinuationStabilizer:
    """Stabilizes block grouping within entries."""
    
    def __init__(self, decay_factor: float = 0.85, max_distance: float = 200.0):
        self.decay_factor = decay_factor
        self.max_distance = max_distance
    
    def compute_continuation_score(
        self,
        block_i: Block,
        block_next: Block,
        context_roles: list[RoleCandidate],
        blocks: list[Block],
    ) -> tuple[float, dict]:
        """
        Compute how confident blocks should continue as same entry.
        
        Returns: (score 0.0-1.0, metadata dict with reasoning)
        """
        
        reasoning = {}
        
        # Check veto rules first
        veto_reason = check_continuation_vetos(block_i, block_next, context_roles)
        if veto_reason:
            reasoning["veto"] = veto_reason
            return 0.0, reasoning  # Hard stop
        
        # Compute distance decay
        distance = block_next.bbox.top - block_i.bbox.bottom
        if distance > self.max_distance:
            reasoning["distance_exceeds_max"] = distance
            return 0.0, reasoning  # Too far away
        
        decay = continuation_decay(distance, self.decay_factor)
        
        # Base continuity score (lexical + structural)
        base_score = self._compute_base_continuity(block_i, block_next, context_roles)
        
        # Apply distance decay
        decayed_score = base_score * decay
        
        # Apply penalty modifiers
        adjusted_score, penalties = apply_penalty_modifiers(decayed_score, block_i, block_next)
        
        reasoning["base_score"] = base_score
        reasoning["distance"] = distance
        reasoning["decay_factor"] = decay
        reasoning["penalties"] = penalties
        reasoning["final_score"] = adjusted_score
        
        return adjusted_score, reasoning
    
    def _compute_base_continuity(
        self,
        block_i: Block,
        block_next: Block,
        context_roles: list[RoleCandidate],
    ) -> float:
        """Compute base continuity without penalties."""
        
        score = 0.0
        
        # Signal 1: Lexical continuity (shared words)
        text_i = set(block_i.text.lower().split())
        text_next = set(block_next.text.lower().split())
        overlap = len(text_i & text_next) / len(text_i | text_next + 0.01)
        score += 0.2 * overlap
        
        # Signal 2: Typography continuity (font similarity)
        font_ratio = min(block_next.font_size, block_i.font_size) / (max(block_next.font_size, block_i.font_size) + 0.1)
        score += 0.2 * font_ratio
        
        # Signal 3: Spacing continuity (normal gap)
        gap = block_next.bbox.top - block_i.bbox.bottom
        gap_score = 1.0 if gap < 10 else 0.5 if gap < 25 else 0.0
        score += 0.2 * gap_score
        
        # Signal 4: Alignment continuity (indentation)
        indent_diff = abs(block_next.x - block_i.x)
        indent_score = 1.0 if indent_diff < 10 else 0.5 if indent_diff < 20 else 0.0
        score += 0.2 * indent_score
        
        # Signal 5: Role type continuity (bullet → bullet good)
        role_i = [r.role_type for r in context_roles if r.block_id == block_i.block_id]
        role_next = [r.role_type for r in context_roles if r.block_id == block_next.block_id]
        
        # Bullet → bullet = good (0.4)
        # Bullet → non-bullet = bad (0.0)
        # Metadata → bullet = bad (0.0)
        # Other → other = neutral (0.2)
        
        role_score = 0.0
        if "BULLET" in role_i and "BULLET" in role_next:
            role_score = 0.4
        elif "BULLET" not in role_i and "BULLET" not in role_next:
            role_score = 0.2
        
        score += 0.2 * role_score
        
        return min(1.0, score)
```

---

---

# 6. LOCAL SEMANTIC COHESION SCORING

## Concept

**Entries should be internally coherent.** Use semantic cohesion to validate groupings.

```python
@dataclass
class CohesionSignals:
    """Signals for entry internal coherence."""
    
    indentation_consistency: float     # 0.0-1.0
    typography_consistency: float      # 0.0-1.0
    timeline_continuity: float         # 0.0-1.0
    bullet_structure: float            # 0.0-1.0
    organization_proximity: float      # 0.0-1.0
    lexical_similarity: float          # 0.0-1.0
```

---

## Cohesion Signals

### Signal 1: Indentation Consistency

```python
def indentation_consistency(blocks: list[Block]) -> float:
    """How consistent are indentation levels in entry?"""
    
    if len(blocks) <= 1:
        return 1.0
    
    # Compute indentation levels
    indents = [b.x for b in blocks]
    indent_changes = [abs(indents[i+1] - indents[i]) for i in range(len(indents)-1)]
    
    # Good if <= 3 distinct indent levels
    distinct_indents = len(set(indents))
    if distinct_indents <= 3:
        indent_score = 1.0
    elif distinct_indents <= 5:
        indent_score = 0.6
    else:
        indent_score = 0.2
    
    # Penalty for large changes
    large_changes = sum(1 for c in indent_changes if c > 30)
    if large_changes > 0:
        indent_score *= (1 - 0.2 * large_changes)
    
    return max(0.0, indent_score)
```

### Signal 2: Typography Consistency

```python
def typography_consistency(blocks: list[Block]) -> float:
    """Font sizes should be consistent within entry."""
    
    if len(blocks) <= 1:
        return 1.0
    
    font_sizes = [b.font_size for b in blocks]
    avg_size = mean(font_sizes)
    
    # Compute coefficient of variation
    variance = mean([(size - avg_size) ** 2 for size in font_sizes])
    std_dev = variance ** 0.5
    cv = std_dev / (avg_size + 0.1)
    
    # Good if CV < 0.15 (low variation)
    if cv < 0.15:
        return 1.0
    elif cv < 0.30:
        return 0.8
    elif cv < 0.50:
        return 0.5
    else:
        return 0.2
```

### Signal 3: Timeline Continuity

```python
def timeline_continuity(blocks: list[Block], roles: list[RoleCandidate]) -> float:
    """Do dates make sense in order?"""
    
    # Find DATE_RANGE roles in entry
    dates = []
    for role in roles:
        if role.role_type == "DATE_RANGE":
            dates.append(role)
    
    if len(dates) == 0:
        return 0.5  # No dates, neutral
    
    if len(dates) == 1:
        return 1.0  # Single date is fine
    
    # Check if dates are in chronological order
    # (This is heuristic - skip complex date parsing)
    
    # Should have ~1 date per entry
    if len(dates) > 3:
        return 0.4  # Too many dates = fragmented
    
    return 0.8
```

### Signal 4: Bullet Structure

```python
def bullet_structure(blocks: list[Block], roles: list[RoleCandidate]) -> float:
    """Are bullets well-formed and grouped?"""
    
    # Find all bullets in entry
    bullets = []
    for i, block in enumerate(blocks):
        if any(r.role_type == "BULLET" and r.block_id == block.block_id for r in roles):
            bullets.append(i)
    
    if len(bullets) == 0:
        return 0.6  # No bullets is OK (e.g., degree)
    
    if len(bullets) == 1:
        return 1.0  # Single bullet fine
    
    # Bullets should be contiguous or nearly contiguous
    bullet_gaps = []
    for i in range(len(bullets) - 1):
        gap = bullets[i+1] - bullets[i]
        bullet_gaps.append(gap)
    
    # Good if all gaps are 1 (contiguous)
    if all(gap == 1 for gap in bullet_gaps):
        return 1.0
    
    # OK if most gaps are small (1-2)
    if sum(1 for gap in bullet_gaps if gap <= 2) / len(bullet_gaps) > 0.8:
        return 0.8
    
    # Bad if gaps are large
    if any(gap > 5 for gap in bullet_gaps):
        return 0.3
    
    return 0.6
```

### Signal 5: Organization Proximity

```python
def organization_proximity(blocks: list[Block], roles: list[RoleCandidate]) -> float:
    """How close is organization to entry start?"""
    
    # Find title (should be first)
    title_idx = None
    for i, block in enumerate(blocks):
        if any(is_entry_title(block, blocks) > 0.7):
            title_idx = i
            break
    
    if title_idx is None:
        return 0.5  # No clear title
    
    # Find organization
    org_indices = []
    for role in roles:
        if role.role_type == "ORGANIZATION":
            for i, block in enumerate(blocks):
                if block.block_id == role.block_id:
                    org_indices.append(i)
    
    if not org_indices:
        return 0.4  # No org found
    
    org_idx = org_indices[0]
    
    # Organization should be close to title (within 2-3 blocks)
    distance = org_idx - title_idx
    
    if distance < 0:
        return 0.3  # Org before title = bad
    elif distance == 1:
        return 1.0  # Immediately after = perfect
    elif distance <= 2:
        return 0.9
    elif distance <= 3:
        return 0.7
    else:
        return 0.3
```

### Signal 6: Lexical Similarity

```python
def lexical_similarity(blocks: list[Block], roles: list[RoleCandidate]) -> float:
    """How similar are blocks lexically (shared vocabulary)?"""
    
    if len(blocks) <= 1:
        return 1.0
    
    all_words = set()
    word_sets = []
    
    for block in blocks:
        words = set(block.text.lower().split())
        word_sets.append(words)
        all_words.update(words)
    
    # Compute pairwise similarity
    similarities = []
    for i in range(len(word_sets)):
        for j in range(i+1, len(word_sets)):
            if len(word_sets[i]) > 0 and len(word_sets[j]) > 0:
                overlap = len(word_sets[i] & word_sets[j]) / len(word_sets[i] | word_sets[j])
                similarities.append(overlap)
    
    if not similarities:
        return 0.5
    
    avg_similarity = mean(similarities)
    
    # Normalize
    if avg_similarity > 0.3:
        return 1.0
    elif avg_similarity > 0.15:
        return 0.7
    else:
        return 0.3
```

---

## SemanticCohesionScorer Class

```python
class SemanticCohesionScorer:
    """Scores semantic coherence of entries."""
    
    def score_entry_coherence(
        self,
        blocks: list[Block],
        roles: list[RoleCandidate],
    ) -> tuple[float, CohesionSignals]:
        """
        Compute internal coherence of entry.
        
        Returns: (coherence_score 0.0-1.0, signal_breakdown)
        """
        
        signals = CohesionSignals(
            indentation_consistency=indentation_consistency(blocks),
            typography_consistency=typography_consistency(blocks),
            timeline_continuity=timeline_continuity(blocks, roles),
            bullet_structure=bullet_structure(blocks, roles),
            organization_proximity=organization_proximity(blocks, roles),
            lexical_similarity=lexical_similarity(blocks, roles),
        )
        
        # Weighted average
        coherence_score = (
            0.15 * signals.indentation_consistency +
            0.15 * signals.typography_consistency +
            0.15 * signals.timeline_continuity +
            0.20 * signals.bullet_structure +
            0.20 * signals.organization_proximity +
            0.15 * signals.lexical_similarity
        )
        
        return coherence_score, signals
    
    def is_coherent(self, coherence_score: float, threshold: float = 0.6) -> bool:
        """Is entry coherent enough to keep?"""
        return coherence_score >= threshold
```

---

---

# 7. DATA MODEL EVOLUTION

## New Models (Phase 1)

### RoleCandidate

```python
@dataclass
class RoleCandidate:
    """Detected role within a block."""
    
    role_id: str                          # UUID
    role_type: str                        # ORGANIZATION | ROLE_TITLE | DATE_RANGE | BULLET | SECTION_HEADING
    
    # Content
    text: str                             # Matched text
    block_id: str                         # Parent block
    
    # Scoring
    confidence: float                     # 0.0-1.0
    confidence_reason: str                # Why confident
    
    # Evidence
    typography_score: float               # Font signals
    lexical_score: float                  # Pattern/keyword match
    contextual_score: float               # Neighbor boost
    
    # Traceability
    reasoning_signals: list[str]
    evidence_references: list[str]
    
    # Ambiguity
    ambiguity_markers: list[str]
```

### EntryBoundaryCandidate

```python
@dataclass
class EntryBoundaryCandidate:
    """Hypothesis of entry boundaries."""
    
    boundary_id: str
    entry_id: str
    section_id: str
    
    # Boundaries
    start_block_index: int
    end_block_index: int
    bbox: BoundingBox
    
    # Confidence
    boundary_confidence: float           # 0.0-1.0
    internal_coherence_score: float
    
    # Signals
    signals: dict[str, float]            # {name: strength}
    title_score: float
    spacing_score: float
    typography_score: float
    metadata_score: float
    
    # Ambiguity
    ambiguity_markers: list[str]
    reason_codes: list[str]
    
    # Traceability
    trace_id: str
    created_at: datetime
```

### SemanticEntryCandidate

```python
@dataclass
class SemanticEntryCandidate:
    """Entry hypothesis with all semantics."""
    
    entry_id: str
    entry_type: str                      # EXPERIENCE | EDUCATION | PROJECT
    section_id: str
    
    # Boundaries
    start_block_index: int
    end_block_index: int
    bbox: BoundingBox
    
    # Detected roles
    organization_roles: list[RoleCandidate]
    role_title_roles: list[RoleCandidate]
    date_range_roles: list[RoleCandidate]
    location_roles: list[RoleCandidate]    # (Phase 2)
    bullet_roles: list[RoleCandidate]
    
    # Ownership
    block_ownership: dict[str, float]      # block_id → confidence
    
    # Confidence
    overall_confidence: float              # 0.0-1.0
    boundary_confidence: float
    coherence_score: float
    
    # Breakdown
    coherence_signals: CohesionSignals
    
    # Ambiguity
    ambiguity_markers: list[str]
    reason_codes: list[str]
    
    # Traceability
    trace_id: str
    created_at: datetime
```

### OwnershipCandidate

```python
@dataclass
class OwnershipCandidate:
    """Which entry does a block belong to?"""
    
    ownership_id: str
    block_id: str
    entry_id: str
    
    # Confidence
    ownership_confidence: float           # 0.0-1.0
    
    # Evidence
    position_score: float                 # Distance to entry anchor
    semantic_score: float                 # Lexical similarity
    typography_score: float               # Font match
    structural_score: float               # Indentation match
    
    # Ambiguity
    ambiguity_markers: list[str]
    
    # Traceability
    trace_id: str
```

---

---

# 8. DEBUGGING + OVERLAYS

## Debugging Architecture

**Need replayable diagnostics at every stage.**

### Debug Artifact Types

```python
@dataclass
class RoleDetectionDebugArtifact:
    """Debug info for role detection."""
    
    section_id: str
    blocks: list[Block]
    detected_roles: list[RoleCandidate]
    false_negatives: list[str]         # Roles we missed
    false_positives: list[str]         # Incorrect detections
```

```python
@dataclass
class BoundaryDetectionDebugArtifact:
    """Debug info for boundary detection."""
    
    section_id: str
    anchors: list[int]                 # Block indices of anchors
    candidates: list[EntryBoundaryCandidate]
    rejected_candidates: list[tuple]   # (start, end, reason)
    overlaps: list[tuple]              # Detected overlaps
```

```python
@dataclass
class ContinuationDebugArtifact:
    """Debug info for continuation scoring."""
    
    section_id: str
    blocks: list[Block]
    continuation_scores: dict[tuple[int, int], float]  # (i, j) → score
    penalty_analysis: dict[tuple[int, int], list[str]]  # (i, j) → penalties
    veto_triggers: dict[tuple[int, int], str]          # (i, j) → veto reason
```

---

## Overlay Visualization

### Entry Boundary Overlays

```typescript
// Frontend entry overlay component (conceptual)

interface EntryOverlayProps {
  entry: SemanticEntryCandidate;
  selected: boolean;
  hovered: boolean;
}

const EntryOverlay = ({ entry, selected, hovered }: EntryOverlayProps) => {
  const strokeColor = selected ? "blue" : hovered ? "green" : "gray";
  const strokeWidth = selected ? 3 : hovered ? 2 : 1;
  const opacity = selected ? 0.8 : hovered ? 0.6 : 0.3;
  
  return (
    <svg>
      {/* Entry outline */}
      <rect
        x={entry.bbox.left}
        y={entry.bbox.top}
        width={entry.bbox.width}
        height={entry.bbox.height}
        fill="none"
        stroke={strokeColor}
        strokeWidth={strokeWidth}
        opacity={opacity}
      />
      
      {/* Entry label */}
      <text
        x={entry.bbox.left}
        y={entry.bbox.top - 10}
        fontSize="12"
        fill={strokeColor}
      >
        Entry: {entry.organization_roles[0]?.text || "Untitled"}
      </text>
    </svg>
  );
};
```

### Role Candidate Overlays

```typescript
// Debug mode: show detected roles
interface RoleCandidateOverlayProps {
  role: RoleCandidate;
  color: string;  // Different color per role type
}

const RoleCandidateOverlay = ({ role, color }: RoleCandidateOverlayProps) => {
  return (
    <div
      style={{
        position: "absolute",
        left: role.block.bbox.left,
        top: role.block.bbox.top,
        width: role.block.bbox.width,
        height: role.block.bbox.height,
        border: `2px dashed ${color}`,
        opacity: role.confidence,
        title: `${role.role_type}: ${role.confidence.toFixed(2)}`,
      }}
    />
  );
};
```

---

## Traceability

Every decision must be replayable.

```python
# Example trace record
trace_entry = {
    "trace_id": "trace_2024_05_20_001",
    "timestamp": "2024-05-20T14:30:00Z",
    "section_id": "sec_1",
    "stage": "boundary_detection",
    "decision": "BOUNDARY_CREATED",
    "entry_id": "entry_1",
    "start_block": 5,
    "end_block": 12,
    "confidence": 0.82,
    "signals": {
        "title_score": 0.85,
        "spacing_score": 0.90,
        "typography_score": 0.75,
    },
    "ambiguities": [],
}

# All traces stored for replay
TRACE_LOG = []
TRACE_LOG.append(trace_entry)

# Can later replay: Load section → recompute → verify same results
```

---

---

# 9. FRONTEND ENTRY INTERACTION

## Current State

Frontend renders section-level overlays only. No entry-level interaction.

## Target State

### Entry Click-to-Focus

**Double-click an entry → zoom + highlight.**

```typescript
const handleEntryDoubleClick = (entry: SemanticEntryCandidate) => {
  setFocusedEntry(entry);
  
  // Zoom to entry bbox
  const viewport = { ...entry.bbox, padding: 20 };
  zoom(viewport);
  
  // Highlight only this entry
  setHighlightedEntries([entry.entry_id]);
  
  // Show inspector panel
  setInspectorOpen(true);
  setInspectorEntry(entry);
};
```

### Entry Hover Inspection

**Hover over entry → show label + confidence.**

```typescript
const handleEntryHover = (entry: SemanticEntryCandidate) => {
  setHoveredEntry(entry);
  
  // Show label
  const label = `${entry.organization_roles[0]?.text || "Entry"} | Confidence: ${entry.overall_confidence.toFixed(2)}`;
  showTooltip(label, entry.bbox.centerX, entry.bbox.centerY);
};
```

### Entry Inspector Panel

```typescript
interface EntryInspectorProps {
  entry: SemanticEntryCandidate;
}

const EntryInspector = ({ entry }: EntryInspectorProps) => {
  return (
    <Panel title={`Entry: ${entry.organization_roles[0]?.text}`}>
      <Tabs>
        <Tab label="Overview">
          <div>Entry Type: {entry.entry_type}</div>
          <div>Confidence: {entry.overall_confidence.toFixed(2)}</div>
        </Tab>
        
        <Tab label="Structure">
          <div>Organization: {entry.organization_roles.map(r => r.text).join(", ")}</div>
          <div>Role Title: {entry.role_title_roles.map(r => r.text).join(", ")}</div>
          <div>Date Range: {entry.date_range_roles.map(r => r.text).join(", ")}</div>
        </Tab>
        
        <Tab label="Bullets">
          <ul>
            {entry.bullet_roles.slice(0, 5).map(bullet => (
              <li key={bullet.role_id}>{bullet.text}</li>
            ))}
          </ul>
        </Tab>
        
        <Tab label="Confidence">
          <ConfidenceBreakdown>
            <ConfidenceBar label="Boundary" value={entry.boundary_confidence} />
            <ConfidenceBar label="Coherence" value={entry.coherence_score} />
            <ConfidenceBar label="Overall" value={entry.overall_confidence} />
          </ConfidenceBreakdown>
        </Tab>
        
        <Tab label="Ambiguities">
          {entry.ambiguity_markers.map(marker => (
            <Alert key={marker} severity="warning">{marker}</Alert>
          ))}
        </Tab>
      </Tabs>
    </Panel>
  );
};
```

---

---

# 10. IMPLEMENTATION PHASES

## Week 1: Foundation

### Backend Tasks

1. **Create `backend/core/entries/` module**
   - File: `__init__.py`
   - File: `models.py` (RoleCandidate, EntryBoundaryCandidate, SemanticEntryCandidate)
   - File: `roles.py` (role detection engines)
   - File: `assembly.py` (EntryAssemblyEngine)
   - File: `continuation.py` (ContinuationStabilizer)
   - File: `scoring.py` (SemanticCohesionScorer)

2. **Implement role detection**
   - Implement `detect_organization()`
   - Implement `detect_role_title()`
   - Implement `detect_date_range()`
   - Implement `detect_bullet()`
   - Implement `detect_section_heading()`
   - Write unit tests (5+ per detector)

3. **Implement boundary detection**
   - Implement `is_entry_title()` scoring
   - Implement spacing gap detection
   - Implement EntryBoundaryCandidate model
   - Write tests

4. **Debug infrastructure**
   - Create debug artifact models
   - Create trace logging system
   - Create replay utilities

### Frontend Tasks

1. **Update visualization shell**
   - Add entry layer to overlay system
   - Create entry overlay component
   - Implement click detection for entries

### Testing & Validation

1. **Test data**
   - Collect 5 diverse test resumes
   - Manually annotate entry boundaries
   - Manually annotate roles

2. **Validation**
   - Run role detectors on 5 resumes
   - Validate F1-score > 0.60 for each role type
   - Generate debug artifacts
   - Manual inspection

3. **Success Criteria**
   - ✅ All 5 detectors working
   - ✅ Role detection F1 ≥ 0.60
   - ✅ Entry boundaries detected
   - ✅ 0 test regressions
   - ✅ Trace logs working

---

## Week 2: Refinement

### Backend Tasks

1. **Implement EntryAssemblyEngine**
   - Implement `find_entry_anchors()`
   - Implement `extend_entry_from_anchor()`
   - Implement `resolve_overlapping_entries()`
   - Implement scoring
   - Write tests

2. **Implement OwnershipCandidateEngine**
   - Implement ownership scoring
   - Implement confidence decay
   - Write tests

3. **Integration**
   - Add entry assembly to pipeline
   - Add feature flag `enable_entry_assembly`
   - Create API endpoint `/api/debug/entries`

### Frontend Tasks

1. **Create entry overlays**
   - Implement entry outline rendering
   - Implement hover + click handling
   - Create inspector panel (basic tabs)

2. **Debug visualization**
   - Add role detection overlays (debug mode)
   - Add boundary candidate visualization
   - Add continuation score visualization

### Testing & Validation

1. **Test on 10 resumes**
   - Manual validation of entry boundaries
   - Manual validation of roles
   - Spot-check ownership

2. **Success Criteria**
   - ✅ Entry boundary F1 ≥ 0.65
   - ✅ 80%+ entries manually validated
   - ✅ Ownership scores reasonable
   - ✅ 0 section regressions

---

## Week 3: Stabilization

### Backend Tasks

1. **Implement ContinuationStabilizer**
   - Implement veto rules
   - Implement penalty modifiers
   - Integrate into assembly
   - Write tests

2. **Implement SemanticCohesionScorer**
   - Implement all 6 cohesion signals
   - Integrate into assembly
   - Write tests

3. **Testing & benchmarking**
   - Test on 30 resumes
   - Profile performance
   - Optimize hot paths

### Frontend Tasks

1. **Polish interactions**
   - Smooth animations
   - Responsive inspector
   - Debug mode toggle

2. **Measurement infrastructure**
   - Confidence visualization
   - Ambiguity markers
   - Error rate tracking

### Testing & Validation

1. **Full validation suite**
   - 30 resumes end-to-end
   - Entry boundary F1 target
   - Role extraction accuracy
   - Continuation quality

2. **Success Criteria**
   - ✅ F1-score ≥ 0.65
   - ✅ 90%+ test pass rate
   - ✅ Performance: < 1s per resume
   - ✅ 0 regressions
   - ✅ Code reviews passed
   - ✅ Ready for Phase 2

---

---

# 11. IMPLEMENTATION PRIORITIES

## BUILD NOW (Week 1-3)

**Highest leverage. Core to entry detection.**

| Component | Why | Timeline |
|-----------|-----|----------|
| RoleCandidate model + detectors | Foundation for everything | Week 1 |
| EntryBoundaryCandidate model | Core entry hypothesis | Week 1 |
| EntryAssemblyEngine (5-phase) | Core algorithm | Week 2 |
| Boundary scoring formula | Confidence computation | Week 1-2 |
| Veto rules | Prevent over-merging | Week 3 |
| Penalty modifiers | Stabilize grouping | Week 3 |
| Traceability + debug artifacts | Operational visibility | Week 1-3 |

---

## BUILD NEXT (Phase 2, Weeks 4-6)

**High value. Refinement & frontend.**

| Component | Why | Timeline |
|-----------|-----|----------|
| LocalPropagationEngine | Propagate confidence locally | Week 4 |
| OwnershipCandidateEngine (full) | Block-level ownership | Week 4-5 |
| SemanticCohesionScorer | Validate entry coherence | Week 4-5 |
| Entry inspector UI (full 5 tabs) | Rich entry interaction | Week 5 |
| Entry focus mode | Zoom + highlight | Week 5-6 |
| Role extraction refinement | Improve F1 scores | Week 4-6 |

---

## DO LATER (Phase 3+)

**Nice-to-have. Future layers.**

| Component | Why | Timeline |
|-----------|-----|----------|
| LOCATION role detection | Lower priority (Phase 2) | TBD |
| Cross-entry inference | Complex, low immediate ROI | TBD |
| Entry deduplication | Handle duplicates | TBD |
| Role type classification | Classify entry types | TBD |
| Global optimization | Revisit post-Phase 3 | TBD |

---

---

# 12. ENGINEERING CONSTRAINTS

## Architecture Requirements

### 1. Deterministic-First

- ✅ All decisions from geometry (font, spacing, position, text patterns)
- ✅ No randomness
- ✅ Reproducible from PDF alone
- ✅ Trace logging for replay

### 2. Explainable

- ✅ Every role has confidence_reason
- ✅ Every entry has reason_codes
- ✅ Every veto has reason
- ✅ Every penalty has justification

### 3. Replayable

- ✅ All artifacts serializable
- ✅ Trace log complete
- ✅ Can re-run detection from trace
- ✅ Can verify same results

### 4. Bounded

- ✅ No global optimization
- ✅ No recursive inference
- ✅ Distance limits (max 200pt propagation)
- ✅ Iteration limits (max 3 iterations)
- ✅ No ontology systems

### 5. Frontend-Compatible

- ✅ JSON REST API
- ✅ No binary formats
- ✅ Fast serialization
- ✅ SVG rendering

### 6. Incrementally Evolvable

- ✅ Feature flags (enable_entry_assembly)
- ✅ Backward compatible
- ✅ Can disable without breaking
- ✅ Clear upgrade path to Phase 2

---

## Avoid These Patterns

❌ **Do NOT**:
- Graph databases (use dict + list)
- Ontology systems (use enum + string matching)
- LLM-native parsing (use regex + patterns)
- VLM parsing (use deterministic features)
- Global optimization loops (use local assembly)
- Recursive backtracking (use veto rules)
- Hidden embeddings (use explicit signals)
- Magic numbers without justification (document all thresholds)

---

## Code Quality Standards

### Unit Tests

- **5+ test cases per detector**
- **100% line coverage for core logic**
- **3+ integration tests per phase**
- **Regression test suite (existing code)**

### Code Style

- **Type hints everywhere**
- **Docstrings for public functions**
- **Clear variable names** (not: `s`, `x`, `y`)
- **Small functions** (< 50 lines preferred)
- **No nested depth > 3**

### Documentation

- **Algorithm pseudocode in comments**
- **Scoring formula explicitly stated**
- **All thresholds documented**
- **Edge cases explained**
- **Reasoning logged in artifacts**

---

## Performance Targets

| Metric | Target | Validation |
|--------|--------|-----------|
| Detection time per resume | < 1 sec | pytest -v |
| Role detection accuracy | F1 ≥ 0.60 | 10 test resumes |
| Entry boundary accuracy | F1 ≥ 0.65 | 10 test resumes |
| Memory per resume | < 50MB | profiling run |
| API response time | < 500ms | load test |

---

---

# NEXT IMMEDIATE ACTIONS

**Start Week 1 NOW:**

1. Create `backend/core/entries/` directory
2. Create `models.py` with RoleCandidate, EntryBoundaryCandidate
3. Implement role detectors in `roles.py`
4. Write unit tests for each detector
5. Validate on 5 test resumes
6. Generate debug artifacts

**Success = All 5 role detectors working + F1 ≥ 0.60**

---

**Status**: Ready for implementation kickoff  
**Timeline**: 3 weeks (Week 1-3)  
**Next milestone**: Phase 1 completion with F1 ≥ 0.65
