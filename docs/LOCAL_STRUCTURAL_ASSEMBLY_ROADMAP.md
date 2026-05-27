# LOCAL STRUCTURAL ASSEMBLY PHASE: Implementation Roadmap

**Status**: Phase 2 Implementation | **Timeline**: 8-12 weeks | **Scope**: Entry reconstruction + local semantic hierarchy

---

## PART 1: PHASE OBJECTIVE

### What This Phase Implements

Evolution from **section-level semantic grouping** to **bounded entry-level hierarchical reconstruction**:

```
Current State (Section Blobs):
  Resume
    ├── Section (Experience)
    │     └── [Huge merged content blob]
    └── Section (Education)
          └── [Another merged blob]

Target State (Entry Hierarchy):
  Resume
    ├── Section (Experience)
    │     ├── Entry (Senior Engineer @ Google 2020-2023)
    │     │     ├── ORGANIZATION: Google
    │     │     ├── ROLE_TITLE: Senior Software Engineer
    │     │     ├── DATE_RANGE: 2020-2023
    │     │     └── BULLETS: [Led team..., Improved..., ...]
    │     └── Entry (Software Engineer @ Microsoft 2018-2020)
    │           ├── ORGANIZATION: Microsoft
    │           ├── ROLE_TITLE: Software Engineer
    │           ├── DATE_RANGE: 2018-2020
    │           └── BULLETS: [Developed..., Maintained...]
    └── Section (Education)
          └── Entry (B.S. Computer Science @ CMU 2018)
                ├── ORGANIZATION: Carnegie Mellon University
                ├── DEGREE_TYPE: B.S.
                ├── FIELD: Computer Science
                └── GRADUATION_DATE: 2018
```

### Why This Is The Next Correct Step

**Current Bottleneck**: System groups content into sections but treats each section as a flat content blob. This causes:
- Region inflation (oversized sections)
- Loss of internal structure (can't distinguish entries)
- Semantic fragmentation (related content split across boundaries)
- Weak semantic ownership (blocks don't know which entry they belong to)
- No entry-level interaction (frontend can't highlight individual jobs)

**This Phase Solves**:
- ✓ Entry boundary inference (detect job/project/degree boundaries)
- ✓ Semantic ownership (each block → which entry)
- ✓ Local coherence (entries are internally cohesive)
- ✓ Continuation stability (prevents over-merging)
- ✓ Semantic role detection (org, role, date, bullets)
- ✓ Frontend interaction (click entry → highlight related content)

### Architectural Evolution

**From**: Deterministic extraction + probabilistic section grouping  
**To**: Deterministic extraction + probabilistic section grouping + **bounded local assembly**

```
Evidence Extraction (deterministic)
  ↓
Regional Grouping (probabilistic)
  ↓
Heading/Section Inference (confidence-aware)
  ↓
[NEW] Local Structural Assembly (bounded, local coherence)
  ├─ Entry Boundary Inference
  ├─ Semantic Role Detection
  ├─ Ownership Candidate Generation
  ├─ Local Propagation
  └─ Ambiguity Retention
  ↓
Semantic Reconstruction (ISR)
  ↓
Frontend Visualization & Interaction
```

### How Bounded Reasoning Works

**Key Principle**: Do NOT attempt global optimization. Instead:

1. **Localize**: Each entry is understood within its section only
2. **Propagate**: Confidence spreads to nearby blocks (limited radius)
3. **Converge**: Stop propagation when ambiguity threshold reached
4. **Retain**: Ambiguity remains explicit (not hidden)

**Example**:
- "Senior Engineer" block has HIGH confidence it's a title
- Nearby blocks below it (bullets) inherit ownership of this entry
- Ownership confidence DECAYS with distance
- If gap too large, propagation STOPS

---

## PART 2: LOCAL STRUCTURAL ASSEMBLY DESIGN

### Core Principle

**Local Structural Assembler** = Bounded reasoning engine that:
- Accepts section content (list of blocks)
- Detects entry boundaries within section
- Infers semantic roles (org, title, date, bullets)
- Generates ownership candidates (block → entry)
- Scores local coherence
- Returns entry hierarchy WITH ambiguity markers

### Four Core Engines

#### 1. EntryAssemblyEngine

**Responsibility**: Detect entry boundaries within a section

**Input**: List of blocks within a section  
**Output**: List of `EntryBoundaryCandidate`

```python
@dataclass
class EntryBoundaryCandidate:
    entry_id: str
    section_id: str
    
    # Boundaries
    start_block_index: int
    end_block_index: int
    start_y: float
    end_y: float
    
    # Confidence
    boundary_confidence: float  # 0-1
    start_boundary_strength: float  # How clear is entry start
    end_boundary_strength: float  # How clear is entry end
    
    # Evidence
    reason_codes: list[str]  # e.g., ["TITLE_DETECTED", "DATE_PATTERN_MATCH"]
    ambiguity_markers: list[str]  # e.g., ["UNCLEAR_END_BOUNDARY"]
    
    # Metadata
    blocks: list[Block]  # Blocks in this entry
    bbox: BoundingBox
    local_coherence_score: float


def assemble_entries(section: Section) -> list[EntryBoundaryCandidate]:
    """Detect entry boundaries within section.
    
    Algorithm:
    1. Scan section blocks top-to-bottom
    2. Find entry anchors (likely titles/headings)
    3. Extend from each anchor until boundary detected
    4. Score boundary confidence
    5. Handle overlaps/ambiguities
    6. Return entry candidates with confidence
    """
    
    # Phase 1: Find entry anchors
    anchors = _find_entry_anchors(section)  # Titles, headings
    
    # Phase 2: Extend from each anchor
    candidates = []
    for anchor in anchors:
        entry = _extend_entry_from_anchor(
            section, anchor,
            max_entry_height=300.0,  # Points
            min_boundary_gap=25.0,  # Points - gap signals entry boundary
        )
        candidates.append(entry)
    
    # Phase 3: Handle overlaps
    candidates = _resolve_boundary_overlaps(candidates)
    
    # Phase 4: Score each candidate
    for cand in candidates:
        cand.boundary_confidence = _score_boundary(cand, section)
        cand.local_coherence_score = _score_entry_coherence(cand)
    
    # Phase 5: Mark ambiguities
    for cand in candidates:
        cand.ambiguity_markers = _detect_boundary_ambiguities(cand, section)
    
    return candidates
```

**Signals for Entry Boundaries**:
- **Start**: Title detection (larger font, bold), spacing gap above
- **End**: Spacing gap below, metadata line (dates), next title detected

#### 2. OwnershipCandidateEngine

**Responsibility**: For each block in entry, generate ownership probability

**Input**: `EntryBoundaryCandidate` + section blocks  
**Output**: List of `OwnershipCandidate`

```python
@dataclass
class OwnershipCandidate:
    block_id: str
    entry_id: str
    ownership_confidence: float  # 0-1
    
    # Reasoning
    reasoning_signals: list[str]  # Why this block belongs to entry
    # Examples:
    # - "POSITION_PROXIMITY" (block near entry anchor)
    # - "SEMANTIC_CONTINUITY" (similar content to other entry blocks)
    # - "TYPOGRAPHY_MATCH" (font size matches entry content)
    # - "INDENTATION_ALIGNMENT" (hanging indent pattern)
    # - "BULLET_MARKER" (starts with bullet)
    # - "TEMPORAL_COHERENCE" (within date range if dates present)
    
    # Alternatives
    alternative_entries: list[str]  # Other possible entry owners
    ambiguity_markers: list[str]


def generate_ownership_candidates(
    entry: EntryBoundaryCandidate,
    section: Section,
) -> list[OwnershipCandidate]:
    """Generate ownership candidates for each block.
    
    Algorithm:
    1. For each block in entry range
    2. Score ownership likelihood
    3. Detect alternative owners
    4. Mark ambiguities
    5. Compute confidence decay
    """
    
    ownership_candidates = []
    
    for block_idx in range(entry.start_block_index, entry.end_block_index + 1):
        block = section.blocks[block_idx]
        
        # Score ownership
        confidence = _score_block_ownership(block, entry, section)
        
        # Detect alternatives
        alternatives = _find_alternative_entry_owners(block, entry, section)
        
        # Mark ambiguities
        ambiguities = _detect_ownership_ambiguities(block, entry, confidence)
        
        candidate = OwnershipCandidate(
            block_id=block.block_id,
            entry_id=entry.entry_id,
            ownership_confidence=confidence,
            reasoning_signals=_get_reasoning_signals(block, entry),
            alternative_entries=alternatives,
            ambiguity_markers=ambiguities,
        )
        ownership_candidates.append(candidate)
    
    return ownership_candidates
```

**Ownership Confidence Scoring** (0-1):

```python
def _score_block_ownership(block: Block, entry: Entry, section: Section) -> float:
    """Score how likely block belongs to entry.
    
    Signals (weighted):
    1. Position (0.2): Vertical distance to entry anchor
    2. Semantic (0.3): Content similarity to other entry blocks
    3. Typography (0.2): Font/size consistency
    4. Structure (0.2): Indentation, bullet patterns
    5. Temporal (0.1): Date pattern coherence
    """
    
    score = 0.0
    
    # Signal 1: Position (0.2)
    # Blocks close to title = high ownership
    # Blocks far from title = low ownership
    title_block = _get_entry_anchor(entry)
    distance = abs(block.bbox.y0 - title_block.bbox.y1)
    position_score = _score_distance_decay(distance, max_distance=200.0)
    score += 0.2 * position_score
    
    # Signal 2: Semantic continuity (0.3)
    # Blocks similar to other entry blocks = high ownership
    other_entry_blocks = [b for b in entry.blocks if b.block_id != block.block_id]
    if other_entry_blocks:
        semantic_score = mean([
            _compute_semantic_similarity(block.text, other.text)
            for other in other_entry_blocks
        ])
    else:
        semantic_score = 0.5  # Neutral if no context
    score += 0.3 * semantic_score
    
    # Signal 3: Typography (0.2)
    # Font consistency = high ownership
    title_font_size = title_block.font_size
    if block.font_size and title_font_size:
        size_ratio = block.font_size / title_font_size
        typography_score = 1.0 - min(abs(size_ratio - 0.8) / 0.4, 1.0)
    else:
        typography_score = 0.5
    score += 0.2 * typography_score
    
    # Signal 4: Structure (0.2)
    # Bullets, indentation = high ownership
    structural_score = _score_structural_alignment(block, entry)
    score += 0.2 * structural_score
    
    # Signal 5: Temporal (0.1)
    # If dates extracted from entry, block should be within timeframe
    temporal_score = _score_temporal_coherence(block, entry)
    score += 0.1 * temporal_score
    
    return max(0.0, min(score, 1.0))
```

#### 3. RoleDetectionEngine

**Responsibility**: Identify semantic roles (ORGANIZATION, ROLE_TITLE, DATE_RANGE, BULLETS, etc.)

**Input**: Entry blocks  
**Output**: List of `RoleCandidate`

```python
@dataclass
class RoleCandidate:
    role_id: str
    entry_id: str
    role_type: str  # ORGANIZATION, ROLE_TITLE, DATE_RANGE, BULLET, LOCATION, etc.
    
    # Content
    block_ids: list[str]  # Blocks that form this role
    text: str
    
    # Confidence
    confidence: float  # 0-1
    reasoning_signals: list[str]
    
    # Evidence
    bbox: BoundingBox
    pattern_match: str | None  # e.g., "DATE_PATTERN_2024"
    ambiguity_markers: list[str]


def detect_roles(entry: EntryBoundaryCandidate) -> list[RoleCandidate]:
    """Detect semantic roles within entry.
    
    Roles (for experience entry):
    - ORGANIZATION: Company name
    - ROLE_TITLE: Job title
    - DATE_RANGE: Employment dates
    - LOCATION: City/country
    - BULLET: Achievement bullet
    - DESCRIPTION: Paragraph description
    
    Roles (for education entry):
    - ORGANIZATION: School name
    - DEGREE_TYPE: Bachelor, Master, PhD
    - FIELD: Major/concentration
    - GRADUATION_DATE: Graduation date
    - HONORS: GPA, honors
    - COURSEWORK: Relevant coursework
    
    Algorithm:
    1. Scan entry blocks
    2. Match patterns (dates, keywords, typography)
    3. Group related blocks (bullets)
    4. Score confidence
    5. Mark alternatives
    """
    
    roles = []
    entry_type = _infer_entry_type(entry)  # EXPERIENCE, EDUCATION, PROJECT, etc.
    
    # Patterns to match
    patterns = _get_role_patterns(entry_type)
    
    for block in entry.blocks:
        # Try to match this block to a role pattern
        matched_roles = _match_role_patterns(block, patterns)
        
        for role_type, confidence, signal in matched_roles:
            role = RoleCandidate(
                role_id=f"role_{uuid4().hex}",
                entry_id=entry.entry_id,
                role_type=role_type,
                block_ids=[block.block_id],
                text=block.text,
                confidence=confidence,
                reasoning_signals=[signal],
                bbox=block.bbox,
                pattern_match=_get_pattern_name(block),
                ambiguity_markers=_detect_role_ambiguities(block, role_type),
            )
            roles.append(role)
    
    # Group related roles (e.g., bullets under same role)
    roles = _group_related_roles(roles, entry)
    
    return roles
```

**Role Pattern Library**:

```python
ROLE_PATTERNS = {
    "DATE_RANGE": [
        r"\d{4}\s*[-–]\s*\d{4}",  # 2020 - 2023
        r"\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}",  # 1/2020 - 3/2023
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec).*\d{4}",
        r"(?:present|current|ongoing)",
    ],
    "ORGANIZATION": [
        r"(?:google|microsoft|apple|amazon|meta|meta platforms|netflix|tesla|etc\.)",
        r"(?:university|college|institute|school|academy)",
        # ... more company/org keywords
    ],
    "ROLE_TITLE": [
        r"(?:senior|principal|lead)?\s+(?:engineer|developer|manager|analyst)",
        r"(?:software|hardware|data|product)\s+(?:engineer|developer|architect)",
        # ... more title keywords
    ],
    "LOCATION": [
        r"(?:san francisco|new york|london|toronto|sydney|etc\.)",
        r"(?:[a-z]+),\s+(?:[A-Z]{2})",  # City, STATE pattern
    ],
    "BULLET": [
        r"^[•\-\*→]\s+",  # Bullet marker
        r"^\d+\.\s+",  # Numbered item
    ],
}
```

#### 4. ContinuationResolver

**Responsibility**: Stabilize continuation within entries, prevent over-merging

**Input**: Entry blocks, ownership candidates, role candidates  
**Output**: Refined entry boundaries + continuation confidence

```python
@dataclass
class ContinuationAnalysis:
    entry_id: str
    
    # Continuation confidence between consecutive blocks
    block_pair_scores: list[tuple[str, str, float]]  # (block1_id, block2_id, confidence)
    
    # Boundary candidates within entry
    internal_boundaries: list[str]  # Blocks that might be boundary points
    
    # Continuation events
    continuation_events: list[str]  # "SEMANTIC_JUMP", "TYPOGRAPHY_BREAK", etc.
    
    # Recommendations
    should_split: bool  # Entry should be split into multiple
    split_points: list[int]  # Block indices where split should occur


def resolve_continuation(entry: EntryBoundaryCandidate) -> ContinuationAnalysis:
    """Analyze continuation stability within entry.
    
    Detects:
    1. Semantic discontinuities (topic shifts)
    2. Typography breaks (font changes)
    3. Structural breaks (spacing, indentation)
    4. Temporal inconsistencies (date jumps)
    
    Returns:
    - Continuation confidence scores
    - Potential split points
    - Ambiguity markers
    """
    
    analysis = ContinuationAnalysis(entry_id=entry.entry_id)
    blocks = entry.blocks
    
    # Phase 1: Score pairwise continuation
    for i, (block1, block2) in enumerate(zip(blocks, blocks[1:])):
        continuation_score = _score_continuation(block1, block2)
        analysis.block_pair_scores.append((block1.block_id, block2.block_id, continuation_score))
        
        # Detect breaks
        if continuation_score < 0.4:
            analysis.continuation_events.append(f"WEAK_CONTINUATION_AT_{i}")
            analysis.internal_boundaries.append(block2.block_id)
    
    # Phase 2: Detect semantic jumps
    for i in range(len(blocks) - 1):
        jump = _detect_semantic_jump(blocks[i], blocks[i + 1])
        if jump:
            analysis.continuation_events.append(f"SEMANTIC_JUMP_{i}")
    
    # Phase 3: Detect typography breaks
    for i in range(len(blocks) - 1):
        break_point = _detect_typography_break(blocks[i], blocks[i + 1])
        if break_point:
            analysis.continuation_events.append(f"TYPOGRAPHY_BREAK_{i}")
    
    # Phase 4: Recommend splits
    if len(analysis.internal_boundaries) > 0:
        analysis.should_split = True
        analysis.split_points = [blocks.index(b) for b in analysis.internal_boundaries]
    
    return analysis


def _score_continuation(block1: Block, block2: Block) -> float:
    """Score continuation between two consecutive blocks.
    
    Signals (weighted):
    1. Semantic continuity (0.4): Word overlap, topic similarity
    2. Typography continuity (0.3): Font size, weight, family
    3. Structural continuity (0.2): Indentation, spacing
    4. Temporal continuity (0.1): Date patterns
    """
    
    score = 0.0
    
    # Signal 1: Semantic (0.4)
    words1 = set(block1.text.lower().split())
    words2 = set(block2.text.lower().split())
    overlap = len(words1 & words2) / max(len(words1), len(words2), 1)
    semantic_score = min(1.0, overlap * 2)  # Normalize
    score += 0.4 * semantic_score
    
    # Signal 2: Typography (0.3)
    typography_score = _score_typography_match(block1, block2)
    score += 0.3 * typography_score
    
    # Signal 3: Structural (0.2)
    structural_score = _score_structural_match(block1, block2)
    score += 0.2 * structural_score
    
    # Signal 4: Temporal (0.1)
    temporal_score = _score_temporal_match(block1, block2)
    score += 0.1 * temporal_score
    
    return max(0.0, min(score, 1.0))
```

---

## PART 3: SEMANTIC ENTRY CANDIDATE DESIGN

### Complete SemanticEntryCandidate Model

```python
@dataclass
class SemanticEntryCandidate:
    """Candidate entry within a section with bounded local structure."""
    
    # Identity
    entry_id: str
    section_id: str
    page_indices: list[int]
    
    # Boundaries
    start_block_index: int
    end_block_index: int
    start_y: float
    end_y: float
    bbox: BoundingBox
    
    # Entry classification
    entry_type: str  # EXPERIENCE, EDUCATION, PROJECT, ACHIEVEMENT, etc.
    entry_type_confidence: float  # 0-1
    
    # Detected roles
    organization_candidates: list[RoleCandidate]  # Company, school, etc.
    role_title_candidates: list[RoleCandidate]  # Job title, degree, etc.
    date_range_candidates: list[RoleCandidate]  # Employment, graduation dates
    location_candidates: list[RoleCandidate]  # Office location, city
    bullet_candidates: list[RoleCandidate]  # Achievement bullets
    
    # Block ownership
    block_ownership: dict[str, OwnershipCandidate]  # block_id -> ownership
    
    # Local coherence
    internal_coherence_score: float  # 0-1
    continuation_analysis: ContinuationAnalysis
    boundary_confidence: float  # How sure are boundaries correct
    
    # Confidence & evidence
    overall_confidence: float  # 0-1, weighted average
    reason_codes: list[str]  # Why this entry was detected
    evidence_spans: list[str]  # Specific text fragments supporting detection
    
    # Ambiguity tracking
    ambiguity_markers: list[str]
    # Examples:
    # - "UNCLEAR_END_BOUNDARY"
    # - "OVERLAPPING_WITH_NEXT_ENTRY"
    # - "MISSING_DATE_RANGE"
    # - "SEMANTIC_CONTAMINATION"
    # - "INDENTATION_INCONSISTENT"
    
    # Provenance
    created_at_stage: str  # "entry_assembly"
    trace_id: str  # Debugging reference
    artifacts: dict[str, Any]  # Debug artifacts


class SemanticEntryCandidateFactory:
    """Factory to construct entry candidates from assembly engines."""
    
    def __init__(
        self,
        entry_boundary: EntryBoundaryCandidate,
        ownership_candidates: list[OwnershipCandidate],
        role_candidates: list[RoleCandidate],
        continuation_analysis: ContinuationAnalysis,
    ):
        self.entry_boundary = entry_boundary
        self.ownership_candidates = ownership_candidates
        self.role_candidates = role_candidates
        self.continuation_analysis = continuation_analysis
    
    def build(self) -> SemanticEntryCandidate:
        """Construct complete entry candidate."""
        
        entry = SemanticEntryCandidate(
            entry_id=self.entry_boundary.entry_id,
            section_id=self.entry_boundary.section_id,
            start_block_index=self.entry_boundary.start_block_index,
            end_block_index=self.entry_boundary.end_block_index,
            start_y=self.entry_boundary.start_y,
            end_y=self.entry_boundary.end_y,
            bbox=self.entry_boundary.bbox,
            entry_type=self._infer_entry_type(),
            entry_type_confidence=self._compute_type_confidence(),
            organization_candidates=self._filter_roles("ORGANIZATION"),
            role_title_candidates=self._filter_roles("ROLE_TITLE"),
            date_range_candidates=self._filter_roles("DATE_RANGE"),
            location_candidates=self._filter_roles("LOCATION"),
            bullet_candidates=self._filter_roles("BULLET"),
            block_ownership=self._build_ownership_map(),
            internal_coherence_score=self.continuation_analysis.compute_coherence(),
            continuation_analysis=self.continuation_analysis,
            boundary_confidence=self.entry_boundary.boundary_confidence,
            overall_confidence=self._compute_overall_confidence(),
            reason_codes=self._collect_reason_codes(),
            evidence_spans=self._collect_evidence_spans(),
            ambiguity_markers=self._collect_ambiguities(),
            created_at_stage="entry_assembly",
            trace_id=f"trace_{uuid4().hex}",
            artifacts=self._collect_debug_artifacts(),
        )
        
        return entry
    
    def _infer_entry_type(self) -> str:
        """Infer entry type from role candidates."""
        # Count different role types
        has_org = len(self.organization_candidates) > 0
        has_role_title = len(self.role_title_candidates) > 0
        has_date = len(self.date_range_candidates) > 0
        has_bullets = len(self.bullet_candidates) > 0
        
        # Heuristics
        if has_org and has_role_title and has_date:
            return "EXPERIENCE"
        if has_org and not has_role_title:
            return "EDUCATION"  # Just org = school
        if has_role_title and not has_org:
            return "PROJECT"  # Just title = project
        
        return "UNKNOWN"
    
    def _compute_overall_confidence(self) -> float:
        """Compute entry confidence."""
        # Average of key confidence components
        scores = [
            self.entry_boundary.boundary_confidence,
            self.internal_coherence_score,
            self.continuation_analysis.avg_continuation_confidence(),
            mean([oc.ownership_confidence for oc in self.ownership_candidates]),
        ]
        return mean(scores)
    
    def _build_ownership_map(self) -> dict[str, OwnershipCandidate]:
        """Map block IDs to ownership candidates."""
        return {oc.block_id: oc for oc in self.ownership_candidates}
    
    def _collect_ambiguities(self) -> list[str]:
        """Collect all ambiguity markers."""
        ambiguities = []
        ambiguities.extend(self.entry_boundary.ambiguity_markers)
        ambiguities.extend(self.continuation_analysis.continuation_events)
        for oc in self.ownership_candidates:
            ambiguities.extend(oc.ambiguity_markers)
        return list(set(ambiguities))  # Deduplicate
```

### Scoring Functions

```python
def score_entry_candidate(entry: SemanticEntryCandidate) -> float:
    """Score entry candidate robustness.
    
    Factors:
    1. Boundary clarity (0.3): Start/end boundaries clear?
    2. Internal coherence (0.2): Blocks semantically related?
    3. Role completeness (0.2): Key roles detected?
    4. Ownership clarity (0.2): Blocks unambiguously belong?
    5. No ambiguities (0.1): Free of warnings?
    """
    
    score = 0.0
    
    # Factor 1: Boundary clarity
    boundary_score = entry.boundary_confidence
    score += 0.3 * boundary_score
    
    # Factor 2: Internal coherence
    coherence_score = entry.internal_coherence_score
    score += 0.2 * coherence_score
    
    # Factor 3: Role completeness
    required_roles = _get_required_roles_for_type(entry.entry_type)
    detected_roles = set()
    if entry.organization_candidates:
        detected_roles.add("ORGANIZATION")
    if entry.role_title_candidates:
        detected_roles.add("ROLE_TITLE")
    if entry.date_range_candidates:
        detected_roles.add("DATE_RANGE")
    role_score = len(detected_roles & required_roles) / len(required_roles)
    score += 0.2 * role_score
    
    # Factor 4: Ownership clarity
    ownership_scores = [oc.ownership_confidence for oc in entry.block_ownership.values()]
    ownership_score = mean(ownership_scores) if ownership_scores else 0.5
    score += 0.2 * ownership_score
    
    # Factor 5: Ambiguity penalty
    ambiguity_count = len(entry.ambiguity_markers)
    ambiguity_score = max(0.0, 1.0 - (ambiguity_count * 0.1))
    score += 0.1 * ambiguity_score
    
    return max(0.0, min(score, 1.0))
```

---

## PART 4: ROLE INFERENCE SYSTEM

### Bounded Role Detection

**Core Principle**: Roles are detected via **local pattern matching + contextual scoring**. NOT via global NLP/LLM inference.

### Role Hierarchy

```
Entry
  ├── Organization (Company, School, Project)
  ├── Role/Degree (Title, Degree Type, Field)
  ├── Date Range (Start-End)
  ├── Location (Office, City)
  └── Content
        ├── Bullet (Achievement item)
        └── Description (Paragraph)
```

### Role Detection Pipeline

```python
@dataclass
class RoleDetectionConfig:
    """Configuration for role detection."""
    
    # Pattern matching
    enable_regex_matching: bool = True
    enable_keyword_matching: bool = True
    enable_typography_matching: bool = True
    
    # Confidence thresholds
    min_confidence: float = 0.5
    min_role_score: float = 0.4
    
    # Context window
    max_role_distance: float = 300.0  # Points
    min_role_distance: float = 0.0
    
    # Ambiguity handling
    allow_multiple_roles_per_block: bool = True
    merge_adjacent_roles: bool = True


class RoleInferenceEngine:
    """Detect and score semantic roles within entry."""
    
    def __init__(self, config: RoleDetectionConfig = None):
        self.config = config or RoleDetectionConfig()
        self.pattern_library = self._load_pattern_library()
    
    def detect_roles(
        self,
        entry: SemanticEntryCandidate,
        section: Section,
    ) -> list[RoleCandidate]:
        """Detect roles within entry using bounded local reasoning."""
        
        roles = []
        entry_type = entry.entry_type
        
        # Determine expected roles for this entry type
        expected_roles = _get_role_schema(entry_type)
        
        # Phase 1: Pattern matching
        for block_idx in range(entry.start_block_index, entry.end_block_index + 1):
            block = section.blocks[block_idx]
            
            # Try each pattern
            for role_type in expected_roles:
                pattern_matches = self._match_patterns(block, role_type)
                
                for confidence, signal, pattern_name in pattern_matches:
                    if confidence >= self.config.min_role_score:
                        role = RoleCandidate(
                            role_id=f"role_{uuid4().hex}",
                            entry_id=entry.entry_id,
                            role_type=role_type,
                            block_ids=[block.block_id],
                            text=block.text,
                            confidence=confidence,
                            reasoning_signals=[signal],
                            pattern_match=pattern_name,
                            ambiguity_markers=self._detect_role_ambiguities(block, role_type),
                        )
                        roles.append(role)
        
        # Phase 2: Contextual scoring
        # Boost confidence of roles near anchors
        anchor_block = self._find_entry_anchor(entry, section)
        if anchor_block:
            for role in roles:
                distance = abs(role.bbox.y0 - anchor_block.bbox.y1)
                proximity_boost = max(0.0, 1.0 - (distance / 200.0)) * 0.2
                role.confidence = min(1.0, role.confidence + proximity_boost)
        
        # Phase 3: Grouping (e.g., bullets under same role)
        roles = self._group_related_roles(roles, entry, section)
        
        # Phase 4: Conflict resolution
        roles = self._resolve_role_conflicts(roles)
        
        return roles
    
    def _match_patterns(self, block: Block, role_type: str) -> list[tuple[float, str, str]]:
        """Match block against patterns for role type."""
        
        matches = []
        patterns = self.pattern_library.get(role_type, {})
        
        # Regex patterns
        for pattern_name, regex in patterns.get("regex", {}).items():
            if re.search(regex, block.text, re.IGNORECASE):
                confidence = self._score_regex_match(block, regex, role_type)
                signal = f"REGEX_MATCH_{pattern_name}"
                matches.append((confidence, signal, pattern_name))
        
        # Keyword patterns
        for pattern_name, keywords in patterns.get("keywords", {}).items():
            keyword_score = self._score_keyword_match(block, keywords)
            if keyword_score > 0.3:
                signal = f"KEYWORD_MATCH_{pattern_name}"
                matches.append((keyword_score, signal, pattern_name))
        
        # Typography patterns
        typography_score = self._score_typography_match_for_role(block, role_type)
        if typography_score > 0.5:
            signal = "TYPOGRAPHY_MATCH"
            matches.append((typography_score, signal, "typography"))
        
        return matches
    
    def _load_pattern_library(self) -> dict[str, dict]:
        """Load pattern library for role detection."""
        
        return {
            "ORGANIZATION": {
                "regex": {
                    "company_names": r"(?:google|microsoft|apple|amazon|meta|netflix|tesla|uber)",
                    "university_names": r"(?:harvard|yale|stanford|mit|carnegie mellon|berkeley)",
                    "generic_org": r"(?:\b(?:Inc|LLC|Corp|Ltd|Company|Corporation)\b)",
                },
                "keywords": {
                    "company_indicators": ["company", "corporation", "firm", "startup"],
                    "org_size": ["enterprise", "startup", "small"],
                },
            },
            "ROLE_TITLE": {
                "regex": {
                    "software_roles": r"(?:senior|principal|lead)?\s+(?:software\s+)?engineer",
                    "manager_roles": r"(?:product|engineering|team)\s+manager",
                    "degree_titles": r"(?:bachelor|b\.?s\.?|master|m\.?s\.?|phd|doctorate)",
                },
                "keywords": {
                    "seniority": ["senior", "principal", "lead", "junior", "intern"],
                    "domain": ["software", "hardware", "data", "product", "design"],
                },
            },
            "DATE_RANGE": {
                "regex": {
                    "year_range": r"\d{4}\s*[-–]\s*\d{4}",
                    "month_year": r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}",
                    "present": r"(?:present|current|ongoing)",
                },
            },
            "BULLET": {
                "regex": {
                    "bullet_marker": r"^[•\-\*→]\s+",
                    "numbered": r"^\d+\.\s+",
                },
            },
            # ... more role types
        }
    
    def _score_regex_match(self, block: Block, regex: str, role_type: str) -> float:
        """Score regex match quality."""
        # High confidence if strong match
        # Lower confidence if weak/ambiguous
        match_count = len(re.findall(regex, block.text, re.IGNORECASE))
        text_length = len(block.text.split())
        
        # More matches = higher confidence
        density = match_count / max(text_length, 1)
        confidence = min(1.0, 0.5 + density)
        
        return confidence
    
    def _score_keyword_match(self, block: Block, keywords: list[str]) -> float:
        """Score keyword match."""
        block_words = set(block.text.lower().split())
        keyword_set = set([kw.lower() for kw in keywords])
        
        overlap = len(block_words & keyword_set)
        if overlap == 0:
            return 0.0
        
        # Normalize by block size
        return min(1.0, overlap / len(block_words))
    
    def _group_related_roles(
        self,
        roles: list[RoleCandidate],
        entry: SemanticEntryCandidate,
        section: Section,
    ) -> list[RoleCandidate]:
        """Group related roles (e.g., bullets under org/title)."""
        
        # If entry has ORGANIZATION + ROLE_TITLE, all following BULLET roles
        # belong to them until next ORGANIZATION
        
        org_roles = [r for r in roles if r.role_type == "ORGANIZATION"]
        title_roles = [r for r in roles if r.role_type == "ROLE_TITLE"]
        bullet_roles = [r for r in roles if r.role_type == "BULLET"]
        
        # Link bullets to parent org/title
        for bullet in bullet_roles:
            # Find closest upstream org/title
            nearby_parent = self._find_nearby_parent_role(
                bullet, org_roles + title_roles, section
            )
            if nearby_parent:
                # Add bullet to parent's block_ids
                nearby_parent.block_ids.append(bullet.block_id)
        
        # Remove bullet roles from returned list (they're now part of parent)
        return [r for r in roles if r.role_type != "BULLET"] + bullet_roles
    
    def _resolve_role_conflicts(self, roles: list[RoleCandidate]) -> list[RoleCandidate]:
        """Resolve conflicting role assignments."""
        
        # If block assigned to multiple roles, keep highest confidence
        block_to_roles = defaultdict(list)
        for role in roles:
            for block_id in role.block_ids:
                block_to_roles[block_id].append(role)
        
        # Resolve conflicts
        for block_id, role_list in block_to_roles.items():
            if len(role_list) > 1:
                # Sort by confidence, keep top 1 or 2
                role_list.sort(key=lambda r: -r.confidence)
                
                # Mark alternatives as ambiguous
                for role in role_list[1:]:
                    role.ambiguity_markers.append(
                        f"CONFLICTED_WITH_{role_list[0].role_type}"
                    )
        
        return roles
```

---

## PART 5: CONTINUATION STABILIZATION

### Problem

Current continuation scoring merges unrelated content into oversized blobs. Example:
- Education section: "B.S. Computer Science @ CMU (2018)" → merged with "GPA: 3.8"
- Experience section: "Senior Engineer @ Google (2020-2023)" → merged with unrelated team member bio

### Solution: Veto Rules + Decay

```python
class ContinuationStabilizer:
    """Stabilize continuation scoring to prevent over-merging."""
    
    def __init__(self):
        self.veto_rules = self._load_veto_rules()
        self.decay_config = {
            "max_propagation_distance": 200.0,  # Points
            "max_propagation_iterations": 3,
            "confidence_decay_rate": 0.9,  # Per block
        }
    
    def stabilize_entry_continuation(
        self,
        entry: SemanticEntryCandidate,
        section: Section,
    ) -> ContinuationAnalysis:
        """Stabilize continuation within entry."""
        
        analysis = ContinuationAnalysis(entry_id=entry.entry_id)
        blocks = entry.blocks
        
        # Phase 1: Compute raw continuation scores
        for i, (b1, b2) in enumerate(zip(blocks, blocks[1:])):
            raw_score = self._compute_raw_continuation(b1, b2)
            
            # Phase 2: Apply veto rules
            vetoed = self._check_veto_rules(b1, b2)
            if vetoed:
                final_score = 0.0
                analysis.continuation_events.append(f"VETO_RULE_{vetoed}")
            else:
                # Phase 3: Apply decay
                final_score = self._apply_propagation_decay(raw_score, i)
                
                # Phase 4: Apply penalty modifiers
                penalties = self._detect_penalty_modifiers(b1, b2)
                for penalty_name, penalty_value in penalties:
                    final_score *= penalty_value
                    analysis.continuation_events.append(f"PENALTY_{penalty_name}")
            
            analysis.block_pair_scores.append((b1.block_id, b2.block_id, final_score))
            
            if final_score < 0.3:
                analysis.internal_boundaries.append(b2.block_id)
        
        return analysis
    
    def _load_veto_rules(self) -> list[callable]:
        """Load veto rules that force breaks."""
        
        rules = [
            self._veto_section_heading,
            self._veto_column_boundary,
            self._veto_page_boundary,
            self._veto_large_spacing_gap,
        ]
        return rules
    
    def _check_veto_rules(self, block1: Block, block2: Block) -> str | None:
        """Check if any veto rule applies."""
        
        for rule in self.veto_rules:
            if rule(block1, block2):
                return rule.__name__
        
        return None
    
    def _veto_section_heading(self, b1: Block, b2: Block) -> bool:
        """VETO: Next block is likely a section heading."""
        # Section headings are typically:
        # - Larger font
        # - Bold
        # - Short text
        # - No continuation content
        
        if b2.font_size and b1.font_size:
            size_increase = b2.font_size / b1.font_size
            if size_increase > 1.3:
                return True
        
        if b2.text.isupper() and len(b2.text.split()) < 3:
            return True
        
        return False
    
    def _veto_column_boundary(self, b1: Block, b2: Block) -> bool:
        """VETO: Column boundary detected."""
        # Blocks on different columns don't continue
        
        # If b1 is on right side and b2 is on left side, column boundary
        if b1.bbox.x0 > 0.5 and b2.bbox.x0 < 0.3:
            return True
        
        return False
    
    def _veto_page_boundary(self, b1: Block, b2: Block) -> bool:
        """VETO: Page boundary detected."""
        # Blocks on different pages are treated as boundary
        if b1.page_index != b2.page_index:
            return True
        
        return False
    
    def _veto_large_spacing_gap(self, b1: Block, b2: Block) -> bool:
        """VETO: Large spacing gap indicates boundary."""
        
        spacing = b2.bbox.y0 - b1.bbox.y1
        if spacing > 50.0:  # > 50 points
            return True
        
        return False
    
    def _apply_propagation_decay(self, score: float, distance: int) -> float:
        """Apply confidence decay with distance."""
        
        # Decay = 0.9^distance
        decay = pow(self.decay_config["confidence_decay_rate"], distance)
        return score * decay
    
    def _detect_penalty_modifiers(self, b1: Block, b2: Block) -> list[tuple[str, float]]:
        """Detect penalty modifiers that reduce continuation score."""
        
        penalties = []
        
        # Penalty 1: Metadata transition (-40%)
        if self._is_metadata_transition(b1, b2):
            penalties.append(("METADATA_TRANSITION", 0.6))
        
        # Penalty 2: Topic shift (-50%)
        if self._detect_topic_shift(b1, b2):
            penalties.append(("TOPIC_SHIFT", 0.5))
        
        # Penalty 3: Font size increase (-60%)
        if b1.font_size and b2.font_size:
            if b2.font_size > b1.font_size * 1.15:
                penalties.append(("FONT_SIZE_INCREASE", 0.4))
        
        # Penalty 4: Indentation change (-30%)
        if self._detect_indentation_change(b1, b2):
            penalties.append(("INDENTATION_CHANGE", 0.7))
        
        return penalties
    
    def _is_metadata_transition(self, b1: Block, b2: Block) -> bool:
        """Detect transition to metadata (footer, etc.)."""
        
        # Content block followed by short metadata line
        if len(b1.text.split()) > 10 and len(b2.text.split()) < 3:
            # Check for metadata patterns
            if re.match(r"^\d{1,2}/\d{1,2}/\d{4}|^©|^Page \d+", b2.text):
                return True
        
        return False
    
    def _detect_topic_shift(self, b1: Block, b2: Block) -> bool:
        """Detect abrupt topic change."""
        
        words1 = set(b1.text.lower().split())
        words2 = set(b2.text.lower().split())
        
        overlap = len(words1 & words2) / max(len(words1), len(words2))
        
        # < 15% overlap = topic shift
        if overlap < 0.15 and len(words1) > 5 and len(words2) > 5:
            return True
        
        return False
    
    def _detect_indentation_change(self, b1: Block, b2: Block) -> bool:
        """Detect indentation change."""
        
        indent1 = b1.bbox.x0
        indent2 = b2.bbox.x0
        
        # Significant indentation change
        if abs(indent2 - indent1) > 20.0:
            return True
        
        return False
```

---

## PART 6: BOUNDED LOCAL PROPAGATION

### Principle

Do NOT propagate globally. Instead:

1. **Identify high-confidence anchors** (titles, dates, org names)
2. **Propagate nearby** (within 200 points, max 3 iterations)
3. **Decay confidence** with distance
4. **Stop** when ambiguity threshold reached
5. **Retain** ambiguities as explicit markers

### Implementation

```python
class LocalPropagationEngine:
    """Propagate confidence locally within entries."""
    
    def __init__(self):
        self.config = {
            "max_propagation_distance": 200.0,  # Points
            "max_iterations": 3,
            "confidence_decay": 0.85,
            "ambiguity_threshold": 0.5,  # Stop below this
        }
    
    def propagate_ownership_confidence(
        self,
        entry: SemanticEntryCandidate,
        section: Section,
    ) -> dict[str, float]:
        """Propagate ownership confidence locally.
        
        Returns updated ownership scores for each block.
        """
        
        # Phase 1: Identify anchors (high-confidence blocks)
        anchors = self._identify_anchors(entry, section)
        
        # Phase 2: Initialize scores
        scores = {}
        for block in entry.blocks:
            scores[block.block_id] = entry.block_ownership[block.block_id].ownership_confidence
        
        # Phase 3: Local propagation
        for iteration in range(self.config["max_iterations"]):
            old_scores = scores.copy()
            
            for block in entry.blocks:
                block_id = block.block_id
                current_score = scores[block_id]
                
                # Find nearby high-confidence blocks
                nearby = self._find_nearby_blocks(
                    block, entry.blocks,
                    max_distance=self.config["max_propagation_distance"]
                )
                
                # Compute influence from nearby
                influence = 0.0
                influence_count = 0
                
                for nearby_block in nearby:
                    nearby_score = scores[nearby_block.block_id]
                    if nearby_score > 0.7:  # High confidence neighbor
                        distance = self._compute_distance(block, nearby_block)
                        decay = pow(self.config["confidence_decay"], distance / 50.0)
                        influence += nearby_score * decay
                        influence_count += 1
                
                if influence_count > 0:
                    average_influence = influence / influence_count
                    # Update with 30% influence weight
                    scores[block_id] = 0.7 * current_score + 0.3 * average_influence
            
            # Check convergence
            if self._is_converged(old_scores, scores):
                break
        
        return scores
    
    def _identify_anchors(
        self,
        entry: SemanticEntryCandidate,
        section: Section,
    ) -> list[Block]:
        """Identify high-confidence anchor blocks."""
        
        anchors = []
        
        # Organization blocks
        for role in entry.organization_candidates:
            if role.confidence > 0.8:
                for block_id in role.block_ids:
                    block = self._get_block(block_id, section)
                    anchors.append(block)
        
        # Title blocks
        for role in entry.role_title_candidates:
            if role.confidence > 0.8:
                for block_id in role.block_ids:
                    block = self._get_block(block_id, section)
                    anchors.append(block)
        
        # Date blocks
        for role in entry.date_range_candidates:
            if role.confidence > 0.8:
                for block_id in role.block_ids:
                    block = self._get_block(block_id, section)
                    anchors.append(block)
        
        return anchors
    
    def _find_nearby_blocks(
        self,
        block: Block,
        candidates: list[Block],
        max_distance: float,
    ) -> list[Block]:
        """Find blocks within distance threshold."""
        
        nearby = []
        for candidate in candidates:
            distance = self._compute_distance(block, candidate)
            if distance <= max_distance and distance > 0:
                nearby.append(candidate)
        
        return nearby
    
    def _compute_distance(self, b1: Block, b2: Block) -> float:
        """Compute vertical distance between blocks."""
        
        if b1.bbox.y1 <= b2.bbox.y0:
            return b2.bbox.y0 - b1.bbox.y1
        elif b2.bbox.y1 <= b1.bbox.y0:
            return b1.bbox.y0 - b2.bbox.y1
        else:
            return 0.0  # Overlapping
    
    def _is_converged(self, old: dict, new: dict) -> bool:
        """Check if propagation has converged."""
        
        diffs = []
        for key in old.keys():
            diffs.append(abs(old[key] - new[key]))
        
        max_diff = max(diffs) if diffs else 0.0
        return max_diff < 0.05  # < 5% change
```

---

## PART 7: FRONTEND ENTRY-LEVEL INTERACTION

### Frontend Architecture Evolution

**Current State**: Section-level overlays, no entry structure  
**Target State**: Entry-level interaction with semantic focus mode

### Entry Overlay Component

```typescript
// frontend/components/entry-overlay.tsx
type EntryOverlayProps = {
  entries: SemanticEntryCandidate[];
  pageSize: PageSize;
  zoom: number;
  selectedEntry: SemanticEntryCandidate | null;
  focusedEntry: SemanticEntryCandidate | null;
  onSelectEntry: (entry: SemanticEntryCandidate) => void;
};

export function EntryOverlay({
  entries,
  pageSize,
  zoom,
  selectedEntry,
  focusedEntry,
  onSelectEntry,
}: EntryOverlayProps) {
  return (
    <svg
      className="absolute inset-0 h-full w-full pointer-events-auto"
      width={pageSize.width * zoom}
      height={pageSize.height * zoom}
      viewBox={`0 0 ${pageSize.width * zoom} ${pageSize.height * zoom}`}
      preserveAspectRatio="none"
    >
      {entries.map((entry) => {
        const isSelected = selectedEntry?.entry_id === entry.entry_id;
        const isFocused = focusedEntry?.entry_id === entry.entry_id;
        
        // Render entry outline
        const box = {
          x0: entry.bbox.x0 * zoom,
          y0: entry.bbox.y0 * zoom,
          x1: entry.bbox.x1 * zoom,
          y1: entry.bbox.y1 * zoom,
        };
        
        const strokeColor = isFocused ? "#3b82f6" : isSelected ? "#f59e0b" : "#10b981";
        const strokeWidth = isFocused ? 3 : isSelected ? 2 : 1;
        const opacity = isFocused ? 0.9 : isSelected ? 0.7 : 0.3;
        
        return (
          <g
            key={entry.entry_id}
            onClick={() => onSelectEntry(entry)}
            style={{ cursor: "pointer" }}
          >
            {/* Entry outline */}
            <rect
              x={box.x0}
              y={box.y0}
              width={box.x1 - box.x0}
              height={box.y1 - box.y0}
              fill="none"
              stroke={strokeColor}
              strokeWidth={strokeWidth}
              opacity={opacity}
              rx={4}
            />
            
            {/* Entry label */}
            {(isSelected || isFocused) && (
              <g>
                {/* Title background */}
                <rect
                  x={box.x0}
                  y={Math.max(0, box.y0 - 24)}
                  width={150}
                  height={20}
                  fill={strokeColor}
                  opacity={0.9}
                  rx={4}
                />
                
                {/* Entry type label */}
                <text
                  x={box.x0 + 8}
                  y={Math.max(13, box.y0 - 8)}
                  fill="#fff"
                  fontSize="12"
                  fontWeight="600"
                >
                  {entry.entry_type}: {entry.organization_candidates[0]?.text || "Entry"}
                </text>
              </g>
            )}
            
            {/* Confidence indicator */}
            {entry.overall_confidence && (
              <circle
                cx={box.x1 - 8}
                cy={box.y0 + 8}
                r={4}
                fill={entry.overall_confidence > 0.7 ? "#10b981" : "#f59e0b"}
                opacity={0.8}
              />
            )}
          </g>
        );
      })}
    </svg>
  );
}
```

### Entry Inspector Panel

```typescript
// frontend/components/entry-inspector.tsx
type EntryInspectorProps = {
  entry: SemanticEntryCandidate | null;
  onFocus: (entry: SemanticEntryCandidate) => void;
  onClearFocus: () => void;
};

export function EntryInspector({
  entry,
  onFocus,
  onClearFocus,
}: EntryInspectorProps) {
  if (!entry) {
    return <div className="p-4 text-slate-400">No entry selected</div>;
  }
  
  return (
    <div className="p-4 space-y-4 bg-slate-900 text-white rounded-lg">
      {/* Entry header */}
      <div className="border-b border-slate-700 pb-3">
        <h3 className="text-lg font-semibold">{entry.entry_type}</h3>
        <p className="text-sm text-slate-400">
          {entry.organization_candidates[0]?.text || "Unknown"}
        </p>
      </div>
      
      {/* Confidence */}
      <div>
        <label className="text-xs font-semibold text-slate-300">Confidence</label>
        <div className="flex items-center gap-2 mt-1">
          <div className="flex-1 h-2 bg-slate-700 rounded">
            <div
              className="h-full bg-blue-500 rounded"
              style={{ width: `${entry.overall_confidence * 100}%` }}
            ></div>
          </div>
          <span className="text-xs font-mono">{(entry.overall_confidence * 100).toFixed(0)}%</span>
        </div>
      </div>
      
      {/* Organization */}
      {entry.organization_candidates.length > 0 && (
        <div>
          <label className="text-xs font-semibold text-slate-300">Organization</label>
          <p className="text-sm mt-1">{entry.organization_candidates[0].text}</p>
        </div>
      )}
      
      {/* Role Title */}
      {entry.role_title_candidates.length > 0 && (
        <div>
          <label className="text-xs font-semibold text-slate-300">Role</label>
          <p className="text-sm mt-1">{entry.role_title_candidates[0].text}</p>
        </div>
      )}
      
      {/* Date Range */}
      {entry.date_range_candidates.length > 0 && (
        <div>
          <label className="text-xs font-semibold text-slate-300">Dates</label>
          <p className="text-sm mt-1">{entry.date_range_candidates[0].text}</p>
        </div>
      )}
      
      {/* Bullets */}
      {entry.bullet_candidates.length > 0 && (
        <div>
          <label className="text-xs font-semibold text-slate-300">Achievements</label>
          <ul className="text-sm space-y-1 mt-1">
            {entry.bullet_candidates.slice(0, 3).map((bullet, i) => (
              <li key={i} className="flex gap-2">
                <span className="text-blue-400">•</span>
                <span className="text-slate-300 line-clamp-2">{bullet.text}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      
      {/* Ambiguities */}
      {entry.ambiguity_markers.length > 0 && (
        <div className="bg-yellow-900/20 p-3 rounded border border-yellow-700/30">
          <label className="text-xs font-semibold text-yellow-300">Ambiguity Warnings</label>
          <ul className="text-xs space-y-1 mt-2">
            {entry.ambiguity_markers.slice(0, 3).map((marker, i) => (
              <li key={i} className="text-yellow-200">• {marker}</li>
            ))}
          </ul>
        </div>
      )}
      
      {/* Focus mode button */}
      <button
        onClick={() => onFocus(entry)}
        className="w-full px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded"
      >
        Focus on Entry
      </button>
    </div>
  );
}
```

---

## PART 8: OVERLAY + DEBUGGING EVOLUTION

### Debug Artifacts for Entry Assembly

```python
@dataclass
class LocalStructuralAssemblyArtifacts:
    """Debug artifacts from assembly process."""
    
    # Entry boundaries
    entry_boundary_visualization: dict  # Annotated entry bounds
    
    # Role detection
    role_candidates_per_entry: dict[str, list[RoleCandidate]]
    
    # Ownership
    ownership_heatmap: dict[str, list[float]]  # block_id -> ownership scores
    
    # Continuation
    continuation_analysis_per_entry: dict[str, ContinuationAnalysis]
    
    # Propagation
    propagation_traces: dict[str, list[dict]]  # Iteration-by-iteration propagation
    
    # Ambiguity
    ambiguity_clusters: list[dict]  # Grouped ambiguities
    
    # Timeline
    assembly_timeline: list[dict]  # Timestamps of each phase


class LocalStructuralAssemblyDebugger:
    """Generate debug artifacts for inspection."""
    
    def generate_artifacts(
        self,
        entries: list[SemanticEntryCandidate],
        section: Section,
    ) -> LocalStructuralAssemblyArtifacts:
        """Generate comprehensive debug artifacts."""
        
        artifacts = LocalStructuralAssemblyArtifacts(
            entry_boundary_visualization=self._visualize_boundaries(entries, section),
            role_candidates_per_entry=self._collect_role_candidates(entries),
            ownership_heatmap=self._build_ownership_heatmap(entries),
            continuation_analysis_per_entry=self._collect_continuation_analysis(entries),
            propagation_traces=self._collect_propagation_traces(entries),
            ambiguity_clusters=self._cluster_ambiguities(entries),
            assembly_timeline=self._build_timeline(entries),
        )
        
        return artifacts
    
    def _visualize_boundaries(
        self,
        entries: list[SemanticEntryCandidate],
        section: Section,
    ) -> dict:
        """Visualize entry boundaries for debugging."""
        
        viz = {}
        
        for entry in entries:
            viz[entry.entry_id] = {
                "bbox": {
                    "x0": entry.bbox.x0,
                    "y0": entry.bbox.y0,
                    "x1": entry.bbox.x1,
                    "y1": entry.bbox.y1,
                },
                "boundary_confidence": entry.boundary_confidence,
                "start_boundary_strength": entry.continuation_analysis.block_pair_scores[0][2] if entry.continuation_analysis.block_pair_scores else 0.0,
                "end_boundary_strength": entry.continuation_analysis.block_pair_scores[-1][2] if entry.continuation_analysis.block_pair_scores else 0.0,
                "reason_codes": entry.reason_codes,
            }
        
        return viz
    
    def _build_ownership_heatmap(self, entries: list[SemanticEntryCandidate]) -> dict[str, list[float]]:
        """Build heatmap of ownership confidence per block."""
        
        heatmap = {}
        
        for entry in entries:
            for block_id, ownership in entry.block_ownership.items():
                heatmap[block_id] = ownership.ownership_confidence
        
        return heatmap
    
    def _cluster_ambiguities(self, entries: list[SemanticEntryCandidate]) -> list[dict]:
        """Cluster ambiguity markers by type."""
        
        ambiguities_by_type = defaultdict(list)
        
        for entry in entries:
            for marker in entry.ambiguity_markers:
                ambiguities_by_type[marker].append(entry.entry_id)
        
        return [
            {
                "type": marker_type,
                "count": len(entry_ids),
                "affected_entries": entry_ids,
            }
            for marker_type, entry_ids in ambiguities_by_type.items()
        ]
```

---

## PART 9: DATA MODEL EVOLUTION

### New Models

```python
# backend/models/entry_models.py

@dataclass
class EntryBoundaryCandidate:
    """Entry boundary detected within section."""
    # [See Part 2]

@dataclass
class OwnershipCandidate:
    """Block ownership to entry."""
    # [See Part 2]

@dataclass
class RoleCandidate:
    """Semantic role within entry."""
    # [See Part 4]

@dataclass
class ContinuationAnalysis:
    """Continuation analysis within entry."""
    # [See Part 2]

@dataclass
class SemanticEntryCandidate:
    """Complete entry candidate."""
    # [See Part 3]

@dataclass
class StructuralAssemblyState:
    """State of assembly process."""
    
    section_id: str
    current_phase: str  # "boundary_detection", "ownership_inference", etc.
    entries: list[SemanticEntryCandidate]
    ambiguity_clusters: list[str]
    propagation_iterations: int
    convergence_achieved: bool
```

### API Model Evolution

```python
# backend/models/api_response.py

@dataclass
class EntryResponse:
    """Entry response for frontend."""
    
    entry_id: str
    entry_type: str
    confidence: float
    
    # Extracted roles
    organization: str | None
    role_title: str | None
    date_range: str | None
    location: str | None
    
    # Content
    bullets: list[str]
    
    # Metadata
    bbox: dict
    boundary_confidence: float
    ambiguity_markers: list[str]


@dataclass
class SectionResponse:
    """Section response with entries."""
    
    section_id: str
    section_type: str
    confidence: float
    
    # Entries within section
    entries: list[EntryResponse]
    
    # Section-level metadata
    entry_count: int
    avg_entry_confidence: float
    fragmentation_score: float
    

@dataclass
class SemanticReconstructionResponse:
    """Complete semantic reconstruction."""
    
    document_id: str
    sections: list[SectionResponse]
    
    # Diagnostics
    total_entries: int
    avg_entry_confidence: float
    ambiguity_markers: list[str]
    propagation_summary: dict
```

---

## PART 10: IMPLEMENTATION PHASES

### Phase 1: Foundation (Weeks 1-3)

**Goal**: Basic entry detection + role inference

**Backend Tasks**:
1. Create `backend/core/entries/` module
2. Implement `EntryAssemblyEngine` (boundary detection only)
3. Implement basic `RoleDetectionEngine`
4. Implement `OwnershipCandidateEngine`
5. Create data models (EntryBoundaryCandidate, etc.)
6. Add to pipeline (experimental flag, off by default)
7. Write comprehensive unit tests
8. Test on 10 diverse resumes, manual validation

**Frontend Tasks**:
1. Create entry overlay component (basic)
2. Add entry visualizations to debug view
3. No production UI changes yet

**Debugging**:
1. Create entry boundary visualization
2. Export role candidates to JSON
3. Export ownership heatmap

**Success Criteria**:
- Entry boundaries detected on 10 test resumes
- F1-score ≥ 0.65 for entry boundaries
- Basic roles detected (org, title, dates)
- 0 regressions in section detection

---

### Phase 2: Stabilization (Weeks 3-6)

**Goal**: Stabilize continuation + local propagation

**Backend Tasks**:
1. Implement `ContinuationStabilizer` (veto rules + penalties)
2. Implement `LocalPropagationEngine` (bounded propagation)
3. Update region clustering to use stabilized continuation
4. Implement `LocalStructuralAssemblyDebugger`
5. Create `/api/local-assembly` debug endpoint
6. Comprehensive testing on 30 diverse resumes

**Frontend Tasks**:
1. Improve entry overlay rendering
2. Add entry inspector panel
3. Add ambiguity visualization
4. Update debug dashboard with entry diagnostics

**Debugging**:
1. Continuation analysis visualization
2. Propagation trace export
3. Ambiguity cluster inspector

**Success Criteria**:
- Entry region inflation reduced by 25%
- Continuation stability improved
- Propagation converges within 3 iterations
- 85%+ test resumes have valid entries

---

### Phase 3: Integration (Weeks 6-8)

**Goal**: Production-ready entry interaction

**Backend Tasks**:
1. Enable entry detection by default (high-confidence only)
2. Update semantic reconstruction to include entries
3. Create `/api/semantic/entries` production endpoint
4. Full testing pipeline (50+ resumes)
5. Performance optimization

**Frontend Tasks**:
1. Integrate entry focus mode
2. Complete entry inspector
3. Add entry-level search/filtering
4. Production UI polish

**Integration**:
1. Update main visualization to show entries
2. Update saved document format
3. Update replay system for entries

**Success Criteria**:
- Entry detection production-ready (F1 ≥ 0.75)
- Focus mode smooth & responsive
- 0 performance regressions
- Operator confidence ≥ 4/5

---

## PART 11: IMPLEMENTATION PRIORITIES

### BUILD NOW (Phase 1-2)

**Highest Leverage** (core architecture):

1. **EntryBoundaryCandidate + EntryAssemblyEngine**
   - Most impactful: Enables entry structure
   - Low risk: Deterministic, explainable
   - Unlocks: Role detection, ownership, interaction

2. **ContinuationStabilizer**
   - Solves region inflation immediately
   - High operational impact
   - Prevents over-merging

3. **RoleDetectionEngine** (bounded, local only)
   - Extracts semantic roles
   - Enables entry-level interaction
   - Simple pattern matching

---

### BUILD NEXT (Phase 2-3)

1. **LocalPropagationEngine**
   - Confidence refinement
   - Better ambiguity handling

2. **Entry-Level Frontend Interaction**
   - Focus mode
   - Inspector panel
   - Makes system usable

3. **Debugging & Observability**
   - Artifact generation
   - Visualization

---

### DO LATER (Post-Phase 3)

1. **Entry Deduplication** (same role, different formatting)
2. **Cross-Entry Inference** (find related entries across sections)
3. **Entry Type Classification** (experience vs. project vs. education refinement)
4. **Entry Comparison** (compare entries across resumes)
5. **Advanced Ambiguity Handling** (overlapping entries, split content)
6. **Performance Optimization** (large documents 30+ pages)
7. **Export & Reporting** (entry-level PDF export, comparison reports)

---

### AVOID (Out of Scope)

- ❌ Global semantic optimization (use bounded local only)
- ❌ Graph-based ownership reasoning (keep explainable)
- ❌ LLM-driven role detection (stay heuristic)
- ❌ Automatic entry correction (let user decide)
- ❌ Cross-document entry matching (future phase)
- ❌ Real-time streaming updates (batch only)

---

## PART 12: ENGINEERING CONSTRAINTS

### Must Remain

**Deterministic-First**:
- All decisions reproducible from geometry
- Scores computed from evidence only
- No hidden state or randomness

**Explainable**:
- Reason codes for every decision
- Ambiguity markers retained (not hidden)
- Confidence justified by signals

**Replayable**:
- All stages serializable
- Entry assembly can be re-run
- Artifacts capture full state

**Bounded**:
- No global optimization
- Local propagation only
- Limited iterations (max 3)

**Frontend-Compatible**:
- JSON serialization
- REST API only
- React-friendly

**Incrementally Evolvable**:
- Entry detection can be disabled
- Refinements don't break sections
- Backward API compatible

**Operationally Debuggable**:
- Full trace of decisions
- Ambiguities explicitly marked
- Replayable diagnostics

### Must NOT Introduce

- ❌ **Graph Systems**: No dependency graphs, node/edge abstractions
- ❌ **Ontologies**: No semantic type hierarchies, RDF/OWL
- ❌ **LLM-Native**: No prompt-driven extraction
- ❌ **VLM-First**: No image-based understanding
- ❌ **Global Optimization**: No solver-based assignment
- ❌ **Recursive Inference**: No unlimited propagation
- ❌ **Black-Box Semantics**: All reasoning must be traceable

---

## CONCLUSION

This phase implements the **LOCAL STRUCTURAL ASSEMBLY layer** — the next correct architectural step. It preserves deterministic reasoning while enabling bounded hierarchical understanding.

**From**: "Resume → Section → Content Blob"  
**To**: "Resume → Section → Entry → Roles → Content"

**Architecture remains**: Deterministic extraction + probabilistic inference + bounded local reasoning.

**Next major phase**: Cross-entry inference, multi-page entries, global semantic coherence.

---

**Status**: Ready for engineering review  
**Next step**: Phase 1 kickoff (Week 1)
