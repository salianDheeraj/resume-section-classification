# Resume Intelligence Platform: Implementation Roadmap

**Status**: Production Refinement Phase  
**Last Updated**: 2026-05-20  
**Scope**: Backend semantic refinement + Frontend visualization cleanup  
**Timeline**: 3 implementation phases (6-8 weeks total)

---

## Executive Summary

The system is functionally complete but requires focused refinement:
- **Backend**: Region inflation, weak entry structure, ambiguity calibration
- **Frontend**: Overlay clutter, oversized regions, difficult interaction model

This roadmap preserves the deterministic-first architecture while incrementally improving:
1. Semantic grouping quality (local + entry-level)
2. Frontend interaction fidelity
3. Debugging observability
4. Operational usability

**Key Principle**: System does NOT need perfect reconstruction. Needs stable, usable, debuggable semantic interaction.

---

## PART 1: BACKEND REFINEMENT PLAN

### Current Architecture State

```
Evidence Extraction (deterministic)
  ↓
Deterministic Grouping (regions, blocks)
  ↓
Probabilistic Semantic Tagging (headings, sections, confidence)
  ↓
Semantic Reconstruction (ISR, locality-bounded)
```

**Current Capabilities**:
- Span-level extraction + block assembly
- Adaptive region clustering with continuity scoring
- HeadingCandidateEngine (fuzzy matching, typography scoring)
- SectionCandidate resolution (overlapping span resolution)
- Confidence-aware tagging
- LocalityBoundedSection (strict spatial constraints)

**Current Gaps**:
- No job/project/education **entry** structure
- Region clustering produces oversized blobs
- Continuation scoring too permissive (merges unrelated content)
- Ambiguity handling lacks refinement thresholds
- No semantic cohesion scoring within sections
- Fragmentation (split entries) not detected

---

### Backend Goal 1: Entry-Level Semantic Structure

**Problem**: System groups content into sections but cannot decompose sections into entries (job experiences, projects, education items).

**Entry Types**:
- **Experience Entry**: Job title + org + dates + bullets/descriptions
- **Project Entry**: Project name + description + dates + achievements
- **Education Entry**: Degree + institution + dates + coursework/honors
- **Achievement Entry**: Award name + date + brief description

**Implementation Approach**:

#### New Module: `backend/core/entries/`

**File: `backend/core/entries/candidates.py`**
```python
@dataclass
class SemanticEntryCandidate:
    entry_id: str
    entry_type: str  # "experience", "project", "education", "achievement"
    parent_section_id: str
    
    # Core entry structure
    title_block_ids: list[str]  # Job title, project name, degree
    metadata_block_ids: list[str]  # Org, dates, location
    bullet_block_ids: list[str]  # Achievement/description bullets
    
    # Evidence
    evidence_spans: list[str]  # Specific text fragments supporting classification
    boundary_confidence: float  # 0-1: How confident this entry has clear boundaries
    
    # Metadata
    start_y: float
    end_y: float
    bbox: BoundingBox
    confidence: float
    reason_codes: list[str]
    ambiguity_markers: list[str]
```

**File: `backend/core/entries/detection.py`**

Core detection signals:

```python
def detect_entry_boundaries(section: Section) -> list[SemanticEntryCandidate]:
    """Detect entry boundaries within a section.
    
    Signals:
    1. Title detection: CEO-level text, bold + size change
    2. Date/org metadata: "2020-2022", "Google", "San Francisco"
    3. Bullet continuity: Lines that continue as list items
    4. Indentation grouping: Hanging indent = bullets under entry
    5. Spacing gaps: Large vertical gaps between entries
    6. Semantic cohesion: Related blocks within entry score higher
    """
    candidates = []
    
    # Phase 1: Find entry anchors (likely titles)
    anchors = _find_entry_title_candidates(section)
    
    # Phase 2: Extend from each anchor to find entry extent
    for anchor in anchors:
        extent = _compute_entry_extent(
            section, anchor,
            max_entry_span=250.0,  # Points
            min_boundary_gap=30.0,  # Points
        )
        candidates.append(extent)
    
    # Phase 3: Resolve overlaps
    candidates = _resolve_entry_overlaps(candidates)
    
    # Phase 4: Score each candidate
    for cand in candidates:
        cand.confidence = _score_entry_candidate(cand, section)
    
    return candidates
```

**Entry Title Signals** (typography + lexical):
- Font size increase + bold flag (heading candidate)
- Title case + 1-2 words (not full sentence)
- Followed by metadata line (date, org) or continuation
- Position at entry start (after previous entry)

**Metadata Detection** (dates + org):
```python
METADATA_PATTERNS = [
    r'\d{4}\s*[-–]\s*\d{4}',  # 2020 - 2022
    r'\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}',  # 1/2020 - 3/2022
    r'(?:present|current|ongoing)',  # Current role
]

ORG_KEYWORDS = {
    'google', 'microsoft', 'apple', 'meta', 'amazon',
    'university', 'college', 'institute', 'school',
    'inc', 'llc', 'corp', 'ltd', 'company',
}
```

**Bullet Grouping** (indentation + continuity):
```python
def detect_bullet_groups(section: Section) -> list[list[Block]]:
    """Group blocks into bullet lists.
    
    Signals:
    - Indentation consistency (second + subsequent bullets align)
    - List markers (•, -, *, →, etc.)
    - Font continuity within group
    - Semantic relatedness (content similarity)
    """
    groups = []
    current_group = None
    
    for block in section.blocks:
        if is_bullet_marker(block.text):
            # New bullet
            if current_group and is_list_continuation(current_group, block):
                current_group.append(block)
            else:
                if current_group:
                    groups.append(current_group)
                current_group = [block]
        elif current_group and is_bullet_continuation(current_group, block):
            # Continuation of bullet (wrapped line)
            current_group.append(block)
        else:
            # Not a bullet
            if current_group:
                groups.append(current_group)
                current_group = None
    
    if current_group:
        groups.append(current_group)
    
    return groups
```

**Entry Extent Scoring**:
```python
def _score_entry_candidate(candidate: SemanticEntryCandidate, section: Section) -> float:
    """Score entry candidate on multiple signals.
    
    Weighted factors:
    - Boundary clarity (0.3): Gap scores at start/end
    - Internal cohesion (0.3): Semantic similarity between blocks
    - Continuation integrity (0.2): Bullet grouping quality
    - Structural signals (0.2): Date/org/title presence
    """
    
    score = 0.0
    
    # Factor 1: Boundary clarity
    start_gap = candidate.start_y - _get_prev_entry_end_y(candidate)
    end_gap = _get_next_entry_start_y(candidate) - candidate.end_y
    boundary_score = min(1.0, (start_gap + end_gap) / 60.0)  # 60pt = clear boundary
    score += 0.3 * boundary_score
    
    # Factor 2: Internal cohesion
    blocks = _get_entry_blocks(candidate, section)
    cohesion_score = _compute_semantic_cohesion(blocks)
    score += 0.3 * cohesion_score
    
    # Factor 3: Continuation integrity
    bullet_groups = detect_bullet_groups_in_entry(candidate, section)
    continuation_score = len(bullet_groups) / (len(blocks) + 0.1)
    score += 0.2 * min(1.0, continuation_score)
    
    # Factor 4: Structural signals
    has_title = len(candidate.title_block_ids) > 0
    has_date = _contains_date_pattern(candidate)
    has_bullets = len(bullet_groups) > 0
    structural_score = (has_title + has_date + has_bullets) / 3.0
    score += 0.2 * structural_score
    
    return score
```

**Cohesion Scoring** (semantic similarity):
```python
def _compute_semantic_cohesion(blocks: list[Block]) -> float:
    """Score semantic coherence within entry.
    
    Signals:
    - Lexical overlap (shared keywords)
    - Temporal consistency (dates close together)
    - Typography consistency (font size stable)
    - Absence of section heading (should break)
    """
    if len(blocks) <= 1:
        return 1.0
    
    scores = []
    
    # Lexical continuity between consecutive blocks
    for prev, curr in zip(blocks, blocks[1:]):
        overlap = _compute_lexical_overlap(prev.text, curr.text)
        # Penalize large semantic jumps
        if overlap < 0.1:
            overlap = 0.1
        scores.append(overlap)
    
    # Temporal consistency: dates don't jump backward
    dates = _extract_all_dates(blocks)
    if len(dates) > 1:
        temporal_consistency = _check_temporal_order(dates)
        scores.append(temporal_consistency)
    
    # Typography stability
    font_sizes = [b.font_size for b in blocks if b.font_size]
    if font_sizes:
        size_variance = 1.0 - (stdev(font_sizes) / median(font_sizes))
        scores.append(max(0.0, size_variance))
    
    return mean(scores) if scores else 0.5
```

---

### Backend Goal 2: Refined Continuation Scoring

**Problem**: Current continuation score too permissive. Merges unrelated content into oversized regions.

**Current Logic** (in `regions.py`):
```python
def _continuity_score(previous, current, page, metrics):
    # Weighted average of:
    # - Horizontal overlap
    # - Lexical continuity
    # - Font continuity
    # - Alignment
```

**Problem Cases**:
- Large education section merges with unrelated achievements
- Experience section bloats with metadata footer content
- Project descriptions merge with unrelated technical skills

**Refinement Strategy**:

**File: `backend/core/grouping/continuation_refinement.py`**

```python
def _compute_refined_continuity_score(
    previous: Block,
    current: Block,
    page: Page,
    metrics: AdaptiveMetrics,
    context: GroupingContext,
) -> tuple[float, list[str], dict]:
    """Refined continuity scoring with penalty thresholds.
    
    New approach:
    1. Compute base continuity score (existing logic)
    2. Apply penalty modifiers (context-aware)
    3. Apply veto conditions (hard breaks)
    """
    
    base_score, base_reasons, base_details = _compute_base_continuity_score(
        previous, current, page, metrics
    )
    
    # Apply penalty modifiers
    adjusted_score = base_score
    penalties = []
    
    # Penalty 1: Metadata break detected
    if _is_metadata_transition(previous, current):
        adjusted_score *= 0.4
        penalties.append("METADATA_TRANSITION_PENALTY")
    
    # Penalty 2: Semantic topic shift
    if _detect_semantic_topic_shift(previous, current):
        adjusted_score *= 0.5
        penalties.append("TOPIC_SHIFT_PENALTY")
    
    # Penalty 3: Font size increase (new section?)
    if current.font_size and previous.font_size:
        size_ratio = current.font_size / previous.font_size
        if size_ratio > 1.2:  # 20% size increase
            adjusted_score *= 0.6
            penalties.append("FONT_SIZE_INCREASE_PENALTY")
    
    # Veto conditions: Force break
    if _veto_merge(previous, current, page):
        adjusted_score = 0.0
        penalties.append("VETO_MERGE")
    
    # Return adjusted score with explanation
    return adjusted_score, base_reasons + penalties, {
        **base_details,
        "adjusted_score": adjusted_score,
        "penalties": penalties,
        "base_score": base_score,
    }


def _is_metadata_transition(previous: Block, current: Block) -> bool:
    """Detect footer/metadata transitions.
    
    Signals:
    - Previous block ends with punctuation/period (content end)
    - Current block is short + likely metadata
    - Footer-like patterns (page number, date footer)
    """
    prev_text = previous.text.strip()
    curr_text = current.text.strip()
    
    # Content-end signals
    if prev_text.endswith(('.', '!', '?', '•', '):
        # Could be end of section
        if _is_footer_like(curr_text) or _is_metadata_line(curr_text):
            return True
    
    # Metadata line patterns
    metadata_patterns = [
        r'^(?:Page|p\.|pp\.)\s*\d+',  # Page numbers
        r'^\d{1,2}/\d{1,2}/\d{4}',  # Dates
        r'^©.*\d{4}',  # Copyright
        r'^last updated',  # Timestamps
    ]
    
    for pattern in metadata_patterns:
        if re.match(pattern, curr_text, re.IGNORECASE):
            return True
    
    return False


def _detect_semantic_topic_shift(previous: Block, current: Block) -> bool:
    """Detect abrupt semantic topic changes.
    
    Uses lexical overlap + keyword specificity.
    """
    prev_words = set(previous.text.lower().split())
    curr_words = set(current.text.lower().split())
    
    overlap = len(prev_words & curr_words) / max(len(prev_words), len(curr_words))
    
    # If < 15% overlap, likely topic shift
    if overlap < 0.15:
        # Exception: very short blocks (metadata)
        if len(prev_words) > 5 and len(curr_words) > 5:
            return True
    
    return False


def _veto_merge(previous: Block, current: Block, page: Page) -> bool:
    """Hard conditions that force break.
    
    Examples:
    - Explicit section heading detected
    - Column boundary crossed
    - Page break boundary
    """
    
    # Veto 1: Next block is a section heading
    if _is_section_heading(current):
        return True
    
    # Veto 2: Column change detected
    if _detect_column_boundary(previous, current, page):
        return True
    
    return False
```

---

### Backend Goal 3: Semantic Cohesion Scoring (Within Sections)

**Purpose**: Score how cohesive a section is internally. Lower cohesion = more fragmentation.

**File: `backend/core/sections/cohesion.py`**

```python
@dataclass
class SectionCohesionAnalysis:
    section_id: str
    overall_cohesion: float  # 0-1
    block_cohesion_scores: list[float]  # Per-block score
    fragmentation_events: list[str]  # Places where cohesion drops
    entry_boundary_confidence: list[float]  # If entries detected
    recommendation: str  # "stable", "fragmented", "needs_refinement"


def analyze_section_cohesion(section: Section) -> SectionCohesionAnalysis:
    """Analyze semantic cohesion within a section.
    
    Dimensions:
    1. Lexical continuity: Word overlap between consecutive blocks
    2. Temporal continuity: Date patterns remain consistent
    3. Typography stability: Font properties don't jump abruptly
    4. Structural integrity: Bullet groups remain intact
    5. Metadata placement: Metadata doesn't fragment structure
    """
    
    blocks = _get_section_blocks(section)
    if not blocks:
        return SectionCohesionAnalysis(
            section_id=section.section_id,
            overall_cohesion=0.0,
            block_cohesion_scores=[],
            fragmentation_events=[],
            entry_boundary_confidence=[],
            recommendation="empty",
        )
    
    # Compute pairwise cohesion scores
    cohesion_scores = []
    fragmentation_events = []
    
    for i, (prev, curr) in enumerate(zip(blocks, blocks[1:])):
        pairwise = _compute_pairwise_cohesion(prev, curr)
        cohesion_scores.append(pairwise)
        
        # Detect fragmentation boundaries
        if pairwise < 0.4:
            fragmentation_events.append({
                "index": i,
                "score": pairwise,
                "prev_text": prev.text[:50],
                "curr_text": curr.text[:50],
            })
    
    # Overall cohesion = mean of pairwise scores
    overall = mean(cohesion_scores) if cohesion_scores else 0.5
    
    # Detect entry boundaries if present
    entry_boundaries = []
    for event in fragmentation_events:
        if _is_likely_entry_boundary(event):
            entry_boundaries.append(1.0 - event["score"])  # High = clear boundary
    
    # Recommendation
    recommendation = "stable"
    if overall < 0.5:
        recommendation = "fragmented"
    if overall < 0.3 and len(fragmentation_events) > 2:
        recommendation = "needs_refinement"
    
    return SectionCohesionAnalysis(
        section_id=section.section_id,
        overall_cohesion=overall,
        block_cohesion_scores=cohesion_scores,
        fragmentation_events=fragmentation_events,
        entry_boundary_confidence=entry_boundaries,
        recommendation=recommendation,
    )


def _compute_pairwise_cohesion(prev: Block, curr: Block) -> float:
    """Compute cohesion between two consecutive blocks.
    
    Weighted factors:
    - Lexical overlap (0.4)
    - Typography continuity (0.3)
    - Temporal consistency (0.2)
    - Structural signal (0.1)
    """
    score = 0.0
    
    # Factor 1: Lexical overlap (0.4)
    lexical = _compute_lexical_overlap(prev.text, curr.text)
    score += 0.4 * lexical
    
    # Factor 2: Typography continuity (0.3)
    typography = _compute_typography_continuity(prev, curr)
    score += 0.3 * typography
    
    # Factor 3: Temporal consistency (0.2)
    temporal = _compute_temporal_consistency(prev, curr)
    score += 0.2 * temporal
    
    # Factor 4: Structural signals (0.1)
    structural = _compute_structural_signals(prev, curr)
    score += 0.1 * structural
    
    return max(0.0, min(score, 1.0))
```

---

### Backend Goal 4: Local Grouping Refinement

**Problem**: Oversized regions. Need tighter local grouping within sections.

**File: `backend/core/local_grouping/refinement.py`**

**Current State**: LocalGroup exists but underdeveloped.

**Enhancement**:

```python
@dataclass
class LocalGroupRefinement:
    """Refined local grouping within sections."""
    
    # Current LocalGroup capabilities
    parent_section_id: str
    fragment_ids: list[str]
    group_type: str  # "entry_group", "metadata_group", "list_group"
    
    # NEW: Entry-aware grouping
    entry_candidate_id: str | None  # Link to SemanticEntryCandidate
    entry_type: str | None  # "experience", "project", "education"
    
    # NEW: Boundary confidence
    start_boundary_confidence: float  # How clear is entry start
    end_boundary_confidence: float  # How clear is entry end
    
    # NEW: Content structure
    title_fragments: list[str]  # Entry title
    metadata_fragments: list[str]  # Dates, org, location
    content_fragments: list[str]  # Descriptions, bullets
    
    # NEW: Semantic anchors
    primary_anchor: str | None  # Main semantic anchor (title)
    secondary_anchors: list[str]  # Supporting anchors (dates)


def refine_local_grouping(section: Section) -> list[LocalGroupRefinement]:
    """Refine local grouping within section.
    
    Steps:
    1. Detect entry boundaries
    2. Group blocks into entries
    3. Score entry cohesion
    4. Tag internal structure (title/metadata/content)
    5. Establish semantic anchors
    """
    
    entry_candidates = detect_entry_boundaries(section)
    refined_groups = []
    
    for entry in entry_candidates:
        group = LocalGroupRefinement(
            parent_section_id=section.section_id,
            entry_candidate_id=entry.entry_id,
            entry_type=entry.entry_type,
            fragment_ids=_get_entry_fragment_ids(entry, section),
            group_type="entry_group",
            start_boundary_confidence=_score_boundary(entry, "start"),
            end_boundary_confidence=_score_boundary(entry, "end"),
            title_fragments=_extract_title_fragments(entry),
            metadata_fragments=_extract_metadata_fragments(entry),
            content_fragments=_extract_content_fragments(entry),
            primary_anchor=_find_primary_anchor(entry),
            secondary_anchors=_find_secondary_anchors(entry),
        )
        refined_groups.append(group)
    
    return refined_groups
```

---

## PART 2: ENTRY DETECTION IMPLEMENTATION PLAN

### Phase 1: Foundation (Weeks 1-2)

**Backend Deliverables**:
1. Create `backend/core/entries/` module
2. Implement `SemanticEntryCandidate` model
3. Implement basic title detection (typography + lexical)
4. Implement metadata pattern detection (dates, org)
5. Implement basic entry extent scoring
6. Add to pipeline as experimental stage (off by default)

**Tests**:
- Unit tests for title detection (10 test resumes with known job titles)
- Unit tests for date detection (edge cases: "present", ranges, single dates)
- Integration tests: 5 test documents, manual validation

**Expected Output**:
- Entries detected on test suite with 70%+ accuracy (entry boundaries)
- Entry candidates serialized in API response

---

### Phase 2: Refinement (Weeks 2-3)

**Backend Deliverables**:
1. Bullet group detection (indentation + markers)
2. Entry extent refinement (reduce oversizing)
3. Semantic cohesion scoring
4. Ambiguity handling for overlapping entries
5. Entry type classification (experience vs. project vs. education)

**Refinements**:
- Better continuation scoring within entries
- Penalty modifiers for metadata transitions
- Fragmentation detection within entries

**Tests**:
- Test on 20 diverse resumes
- Manual review of edge cases
- Compare entry boundaries to gold-standard annotations

**Expected Output**:
- 75%+ entry detection accuracy
- Reduced region inflation
- Entry types correctly classified

---

### Phase 3: Integration (Week 3)

**Backend Deliverables**:
1. Enable entry detection in main pipeline
2. Add entry-level overlay to frontend API
3. Update semantic reconstruction to include entry structure
4. Add entry-level diagnostics to debug inspector

**Integration**:
- Entry candidates returned in geometry API response
- Entry-level visualization in frontend

---

## PART 3: FRONTEND VISUALIZATION REFACTOR

### Current Frontend Architecture

**Components**:
- `VisualizationShell`: Main container, state management
- `PdfViewer`: PDF rendering, page navigation
- `OverlayLayer`: SVG overlay rendering
- `Inspector`: Metadata inspection panel

**Overlay Model** (current):
```typescript
type OverlayKind = "raw" | "region" | "heading" | "section" | "unclassified" | "reading-order";

type OverlayItem = {
  id: string;
  kind: OverlayKind;
  bbox: BoundingBox;
  normalizedBBox?: NormalizedBoundingBox;
  label?: string;
};
```

**Problems**:
1. All overlay kinds rendered simultaneously (visual clutter)
2. Large colored boxes cover resume content
3. No interaction beyond selection
4. No semantic hierarchy (section vs. entry vs. fragment)
5. No confidence visualization

---

### Frontend Goal 1: Overlay Hierarchy + Layer Toggle System

**New Hierarchy**:
```
Layer 0 (Debug): raw, reading-order (hidden by default)
Layer 1 (Sections): section overlays (always visible)
Layer 2 (Entries): entry-level groups (show on hover/click)
Layer 3 (Fragments): fragment-level (show on demand)
Layer 4 (Diagnostics): ambiguity, confidence (show on inspect)
```

**File: `frontend/lib/overlay-hierarchy.ts`**

```typescript
export enum OverlayLayer {
  DEBUG = 0,
  SECTIONS = 1,
  ENTRIES = 2,
  FRAGMENTS = 3,
  DIAGNOSTICS = 4,
}

export type LayerVisibility = {
  [OverlayLayer.DEBUG]: boolean;
  [OverlayLayer.SECTIONS]: boolean;
  [OverlayLayer.ENTRIES]: boolean;
  [OverlayLayer.FRAGMENTS]: boolean;
  [OverlayLayer.DIAGNOSTICS]: boolean;
};

export const DEFAULT_VISIBILITY: LayerVisibility = {
  [OverlayLayer.DEBUG]: false,
  [OverlayLayer.SECTIONS]: true,
  [OverlayLayer.ENTRIES]: false,
  [OverlayLayer.FRAGMENTS]: false,
  [OverlayLayer.DIAGNOSTICS]: false,
};

// Overlay kind to layer mapping
export const OVERLAY_LAYER_MAP: Record<OverlayKind, OverlayLayer> = {
  raw: OverlayLayer.DEBUG,
  "reading-order": OverlayLayer.DEBUG,
  region: OverlayLayer.SECTIONS,
  heading: OverlayLayer.SECTIONS,
  section: OverlayLayer.SECTIONS,
  entry: OverlayLayer.ENTRIES,
  fragment: OverlayLayer.FRAGMENTS,
  ambiguity: OverlayLayer.DIAGNOSTICS,
  confidence: OverlayLayer.DIAGNOSTICS,
};
```

**File: `frontend/components/overlay-controls.tsx`** (new)

```typescript
type OverlayControlsProps = {
  layerVisibility: LayerVisibility;
  onLayerToggle: (layer: OverlayLayer) => void;
  confidenceThreshold: number;
  onConfidenceThresholdChange: (threshold: number) => void;
};

export function OverlayControls({
  layerVisibility,
  onLayerToggle,
  confidenceThreshold,
  onConfidenceThresholdChange,
}: OverlayControlsProps) {
  return (
    <div className="p-4 bg-slate-900 text-white rounded-lg border border-slate-700">
      <div className="space-y-3">
        {/* Layer toggles */}
        <div>
          <h3 className="text-sm font-semibold mb-2">Layers</h3>
          {Object.entries(layerVisibility).map(([layer, visible]) => (
            <label key={layer} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={visible}
                onChange={() => onLayerToggle(Number(layer) as OverlayLayer)}
                className="rounded"
              />
              {LAYER_NAMES[Number(layer)]}
            </label>
          ))}
        </div>

        {/* Confidence threshold */}
        <div>
          <h3 className="text-sm font-semibold mb-2">Confidence Threshold</h3>
          <input
            type="range"
            min="0"
            max="1"
            step="0.1"
            value={confidenceThreshold}
            onChange={(e) => onConfidenceThresholdChange(parseFloat(e.target.value))}
            className="w-full"
          />
          <span className="text-xs text-slate-400">{(confidenceThreshold * 100).toFixed(0)}%</span>
        </div>
      </div>
    </div>
  );
}
```

---

### Frontend Goal 2: Lightweight Overlay Rendering (Outlines + Anchors)

**Problem**: Full-area opaque fills cover resume content.

**Solution**: Switch to outline-based rendering with optional fills on interaction.

**File: `frontend/components/overlay-layer-refined.tsx`**

```typescript
type OverlayRenderMode = "outline" | "fill" | "anchor";

const LAYER_RENDER_MODES: Record<OverlayLayer, OverlayRenderMode> = {
  [OverlayLayer.SECTIONS]: "outline",  // Light outlines only
  [OverlayLayer.ENTRIES]: "anchor",    // Anchor points + labels
  [OverlayLayer.FRAGMENTS]: "outline", // Thin outlines
  [OverlayLayer.DEBUG]: "fill",        // Debug fills
  [OverlayLayer.DIAGNOSTICS]: "fill",  // Diagnostic fills
};

export function OverlayLayerRefined({
  overlays,
  pageSize,
  zoom,
  layerVisibility,
  selectedOverlayId,
  onSelectOverlay,
  confidenceThreshold,
}: OverlayLayerRefinedProps) {
  const filteredOverlays = useMemo(() => {
    return overlays.filter((overlay) => {
      const layer = OVERLAY_LAYER_MAP[overlay.kind];
      if (!layerVisibility[layer]) return false;
      if (overlay.confidence && overlay.confidence < confidenceThreshold) return false;
      return true;
    });
  }, [overlays, layerVisibility, confidenceThreshold]);

  return (
    <svg
      className="absolute inset-0 h-full w-full"
      width={pageSize.width * zoom}
      height={pageSize.height * zoom}
      viewBox={`0 0 ${pageSize.width * zoom} ${pageSize.height * zoom}`}
      preserveAspectRatio="none"
      aria-label="Document overlays"
    >
      {filteredOverlays.map((overlay) => {
        const layer = OVERLAY_LAYER_MAP[overlay.kind];
        const mode = LAYER_RENDER_MODES[layer];
        const isSelected = selectedOverlayId === overlay.id;

        if (mode === "outline") {
          return (
            <OutlineOverlay
              key={overlay.id}
              overlay={overlay}
              zoom={zoom}
              pageSize={pageSize}
              isSelected={isSelected}
              onSelect={() => onSelectOverlay(overlay)}
            />
          );
        }

        if (mode === "anchor") {
          return (
            <AnchorOverlay
              key={overlay.id}
              overlay={overlay}
              zoom={zoom}
              pageSize={pageSize}
              isSelected={isSelected}
              onSelect={() => onSelectOverlay(overlay)}
            />
          );
        }

        return null;
      })}
    </svg>
  );
}

// Outline rendering: lightweight, non-obstructive
function OutlineOverlay({
  overlay,
  zoom,
  pageSize,
  isSelected,
  onSelect,
}: {
  overlay: OverlayItem;
  zoom: number;
  pageSize: PageSize;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const box = normalizedToViewportBox(overlay.normalizedBBox || overlay.bbox, {
    width: pageSize.width * zoom,
    height: pageSize.height * zoom,
  });

  const strokeWidth = isSelected ? 2 : 1;
  const stroke = isSelected ? "#2563eb" : "#62c6b3";
  const opacity = isSelected ? 0.9 : 0.5;

  return (
    <g key={overlay.id} onClick={onSelect} style={{ cursor: "pointer" }}>
      {/* Just the outline, no fill */}
      <rect
        x={box.x0}
        y={box.y0}
        width={box.width}
        height={box.height}
        fill="none"
        stroke={stroke}
        strokeWidth={strokeWidth}
        opacity={opacity}
        rx={2}
      />
      {/* Label on hover/select */}
      {isSelected && (
        <g>
          <rect
            x={box.x0}
            y={Math.max(0, box.y0 - 24)}
            width={Math.max(100, (overlay.label ?? "").length * 7 + 16)}
            height={20}
            fill={stroke}
            opacity={0.95}
            rx={4}
          />
          <text x={box.x0 + 8} y={Math.max(13, box.y0 - 6)} fill="#fff" fontSize="12" fontWeight="600">
            {overlay.label ?? `${overlay.kind} #${overlay.id.slice(0, 4)}`}
          </text>
        </g>
      )}
    </g>
  );
}

// Anchor rendering: minimal, focused on semantic anchor points
function AnchorOverlay({
  overlay,
  zoom,
  pageSize,
  isSelected,
  onSelect,
}: {
  overlay: OverlayItem;
  zoom: number;
  pageSize: PageSize;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const box = normalizedToViewportBox(overlay.normalizedBBox || overlay.bbox, {
    width: pageSize.width * zoom,
    height: pageSize.height * zoom,
  });

  const centerX = (box.x0 + box.x1) / 2;
  const centerY = box.y0; // Anchor at top of entry

  return (
    <g key={overlay.id} onClick={onSelect} style={{ cursor: "pointer" }}>
      {/* Small anchor circle */}
      <circle cx={centerX} cy={centerY} r={isSelected ? 6 : 4} fill={isSelected ? "#f59e0b" : "#fbbf24"} opacity={0.8} />

      {/* Entry bounds outline (faint) */}
      {isSelected && (
        <rect
          x={box.x0}
          y={box.y0}
          width={box.width}
          height={box.height}
          fill="none"
          stroke="#f59e0b"
          strokeWidth={1}
          opacity={0.5}
          strokeDasharray="4"
        />
      )}

      {/* Label below anchor */}
      {isSelected && (
        <text
          x={centerX}
          y={centerY - 12}
          textAnchor="middle"
          fill="#f59e0b"
          fontSize="11"
          fontWeight="600"
          className="pointer-events-none"
        >
          {overlay.label ?? overlay.kind}
        </text>
      )}
    </g>
  );
}
```

---

### Frontend Goal 3: Interaction Model (Click + Hover)

**Current Model**: Select overlay → show in inspector

**Refined Model**:
- **Hover**: Show label + highlight outline
- **Click**: Show full details in sidebar + expand entry bounds
- **Double-click**: Focus mode (zoom to entry, highlight only related entries)
- **Escape**: Deselect

**File: `frontend/hooks/useSemanticInteraction.ts`** (new)

```typescript
export enum InteractionMode {
  IDLE = "idle",
  HOVER = "hover",
  SELECTED = "selected",
  FOCUSED = "focused",
}

export type InteractionState = {
  mode: InteractionMode;
  selectedOverlayId: string | null;
  focusedEntryId: string | null;
  hoveredOverlayId: string | null;
  relatedOverlayIds: string[];
};

export function useSemanticInteraction() {
  const [state, setState] = useState<InteractionState>({
    mode: InteractionMode.IDLE,
    selectedOverlayId: null,
    focusedEntryId: null,
    hoveredOverlayId: null,
    relatedOverlayIds: [],
  });

  const selectOverlay = (overlay: OverlayItem) => {
    if (state.selectedOverlayId === overlay.id) {
      // Double-click: enter focus mode
      setState((prev) => ({
        ...prev,
        mode: InteractionMode.FOCUSED,
        focusedEntryId: overlay.id,
        relatedOverlayIds: _findRelatedOverlays(overlay),
      }));
    } else {
      // Single click: select
      setState((prev) => ({
        ...prev,
        mode: InteractionMode.SELECTED,
        selectedOverlayId: overlay.id,
      }));
    }
  };

  const hoverOverlay = (overlay: OverlayItem | null) => {
    setState((prev) => ({
      ...prev,
      mode: overlay ? InteractionMode.HOVER : InteractionMode.IDLE,
      hoveredOverlayId: overlay?.id ?? null,
    }));
  };

  const exitFocusMode = () => {
    setState((prev) => ({
      ...prev,
      mode: InteractionMode.IDLE,
      focusedEntryId: null,
      relatedOverlayIds: [],
    }));
  };

  return { state, selectOverlay, hoverOverlay, exitFocusMode };
}
```

---

### Frontend Goal 4: Inspector Refinement

**Current Inspector**: Shows overlay metadata only

**Refined Inspector** (5 views):

1. **Overview Tab**: Section type, confidence, entry count
2. **Structure Tab**: Entry boundaries, entry type, metadata extracted
3. **Confidence Tab**: Confidence scores per entry, ambiguity markers
4. **Content Tab**: Raw text content with highlighting
5. **History Tab**: All decisions (parsing order, merges, penalties)

**File: `frontend/components/inspector-refined.tsx`**

```typescript
type InspectorTab = "overview" | "structure" | "confidence" | "content" | "history";

export function InspectorRefined({
  overlay,
  document,
  entryData,
}: InspectorRefinedProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("overview");

  return (
    <div className="flex flex-col h-full bg-slate-900 text-white rounded-lg border border-slate-700 p-4">
      {/* Tab navigation */}
      <div className="flex gap-2 border-b border-slate-700 mb-4">
        {(["overview", "structure", "confidence", "content", "history"] as InspectorTab[]).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-3 py-2 text-sm font-medium ${
              activeTab === tab ? "border-b-2 border-blue-500" : "text-slate-400"
            }`}
          >
            {tab.charAt(0).toUpperCase() + tab.slice(1)}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-y-auto">
        {activeTab === "overview" && <OverviewTab overlay={overlay} document={document} />}
        {activeTab === "structure" && <StructureTab entryData={entryData} />}
        {activeTab === "confidence" && <ConfidenceTab overlay={overlay} />}
        {activeTab === "content" && <ContentTab overlay={overlay} document={document} />}
        {activeTab === "history" && <HistoryTab overlay={overlay} document={document} />}
      </div>
    </div>
  );
}

function StructureTab({ entryData }: { entryData: EntryData }) {
  return (
    <div className="space-y-3">
      <div>
        <h4 className="text-sm font-semibold mb-2">Entry Type</h4>
        <span className="inline-block px-2 py-1 bg-slate-700 text-xs rounded">
          {entryData.entry_type || "unknown"}
        </span>
      </div>

      <div>
        <h4 className="text-sm font-semibold mb-2">Structure</h4>
        <ul className="space-y-1 text-xs">
          {entryData.title_fragments?.length > 0 && (
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 bg-yellow-400 rounded-full"></span>
              <span>Title: {entryData.title_fragments[0]}</span>
            </li>
          )}
          {entryData.metadata_fragments?.length > 0 && (
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 bg-blue-400 rounded-full"></span>
              <span>Metadata: {entryData.metadata_fragments.join(", ")}</span>
            </li>
          )}
          {entryData.bullet_fragment_count && (
            <li className="flex items-center gap-2">
              <span className="w-2 h-2 bg-green-400 rounded-full"></span>
              <span>{entryData.bullet_fragment_count} bullets</span>
            </li>
          )}
        </ul>
      </div>

      <div>
        <h4 className="text-sm font-semibold mb-2">Boundaries</h4>
        <div className="space-y-1 text-xs text-slate-300">
          <p>Start: {entryData.start_boundary_confidence?.toFixed(2)} confidence</p>
          <p>End: {entryData.end_boundary_confidence?.toFixed(2)} confidence</p>
        </div>
      </div>
    </div>
  );
}

function ConfidenceTab({ overlay }: { overlay: OverlayItem }) {
  return (
    <div className="space-y-3">
      <div className="bg-slate-800 p-3 rounded">
        <h4 className="text-sm font-semibold mb-2">Overall Confidence</h4>
        <ConfidenceBar value={overlay.confidence ?? 0.5} />
      </div>

      {overlay.ambiguity_markers && overlay.ambiguity_markers.length > 0 && (
        <div>
          <h4 className="text-sm font-semibold mb-2">Ambiguity Markers</h4>
          <ul className="space-y-1 text-xs">
            {overlay.ambiguity_markers.map((marker, i) => (
              <li key={i} className="text-yellow-300">
                • {marker}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <h4 className="text-sm font-semibold mb-2">Reason Codes</h4>
        <ul className="space-y-1 text-xs font-mono text-slate-400">
          {overlay.reason_codes?.map((code, i) => (
            <li key={i}>• {code}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function ConfidenceBar({ value }: { value: number }) {
  const color = value > 0.7 ? "bg-green-500" : value > 0.4 ? "bg-yellow-500" : "bg-red-500";
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-2 bg-slate-700 rounded overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${value * 100}%` }}></div>
      </div>
      <span className="text-xs font-mono">{(value * 100).toFixed(0)}%</span>
    </div>
  );
}
```

---

## PART 4: SEMANTIC INTERACTION MODEL

### Data Flow: Backend → Frontend

**Current Flow**:
```
Document → Regions/Headings → VisualizationDocument → OverlayItems → SVG Rendering
```

**Refined Flow**:
```
Document 
  → Sections (with SemanticSectionCandidate)
  → Entries (with SemanticEntryCandidate) [NEW]
  → Fragments (LocalGroup refinement) [ENHANCED]
  → SemanticVisualizationDocument [NEW]
  → OverlayLayers (hierarchical) [REFINED]
  → Interaction (hover/click/focus) [NEW]
  → Inspector (detailed diagnostics) [REFINED]
```

### New API Endpoint: Semantic Structure

**Endpoint**: `GET /api/debug/semantic/{document_id}`

**Response**:
```json
{
  "document_id": "...",
  "sections": [
    {
      "section_id": "section_1",
      "section_type": "experience",
      "confidence": 0.92,
      "entries": [
        {
          "entry_id": "entry_1_1",
          "entry_type": "experience",
          "confidence": 0.88,
          "title": "Senior Engineer",
          "metadata": {
            "organization": "Google",
            "dates": "2020-2023",
            "location": "San Francisco, CA"
          },
          "title_bbox": {...},
          "metadata_bbox": {...},
          "content_bbox": {...},
          "bullets": [
            "Led team of 5 engineers...",
            "Improved system performance..."
          ],
          "boundary_confidence": {
            "start": 0.95,
            "end": 0.82
          },
          "cohesion_score": 0.85,
          "ambiguity_markers": []
        }
      ]
    }
  ],
  "diagnostics": {
    "total_sections": 8,
    "total_entries": 23,
    "avg_entry_confidence": 0.81,
    "fragmentation_alerts": 2,
    "ambiguity_clusters": []
  }
}
```

---

## PART 5: DEBUGGING + OBSERVABILITY

### New Diagnostic Dashboard

**File: `frontend/components/diagnostics-dashboard.tsx`** (new)

```typescript
export function DiagnosticsDashboard({ document, geometry }: DiagnosticsDashboardProps) {
  const [activeView, setActiveView] = useState<"overview" | "entries" | "ambiguity">("overview");

  return (
    <div className="grid grid-cols-3 gap-4 p-4 bg-slate-950 text-white rounded-lg">
      {/* Left: Navigation */}
      <div className="col-span-1">
        <nav className="space-y-2">
          {(
            [
              { view: "overview", label: "Overview", icon: "📊" },
              { view: "entries", label: "Entries", icon: "📝" },
              { view: "ambiguity", label: "Ambiguity", icon: "⚠️" },
            ] as const
          ).map(({ view, label, icon }) => (
            <button
              key={view}
              onClick={() => setActiveView(view)}
              className={`w-full text-left px-3 py-2 rounded ${
                activeView === view ? "bg-blue-600" : "hover:bg-slate-800"
              }`}
            >
              {icon} {label}
            </button>
          ))}
        </nav>
      </div>

      {/* Right: Content */}
      <div className="col-span-2">
        {activeView === "overview" && <DiagnosticOverview document={document} />}
        {activeView === "entries" && <DiagnosticEntries geometry={geometry} />}
        {activeView === "ambiguity" && <DiagnosticAmbiguity document={document} />}
      </div>
    </div>
  );
}

function DiagnosticOverview({ document }: { document: VisualizationDocument }) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div className="bg-slate-800 p-3 rounded">
          <p className="text-xs text-slate-400 mb-1">Total Sections</p>
          <p className="text-2xl font-bold">{document.sections?.length ?? 0}</p>
        </div>
        <div className="bg-slate-800 p-3 rounded">
          <p className="text-xs text-slate-400 mb-1">Total Entries</p>
          <p className="text-2xl font-bold">
            {document.sections?.reduce((sum, s) => sum + (s.entries?.length ?? 0), 0) ?? 0}
          </p>
        </div>
        <div className="bg-slate-800 p-3 rounded">
          <p className="text-xs text-slate-400 mb-1">Avg Section Confidence</p>
          <p className="text-2xl font-bold">
            {(
              (document.sections?.reduce((sum, s) => sum + s.confidence, 0) ?? 0) / (document.sections?.length ?? 1)
            ).toFixed(2)}
          </p>
        </div>
        <div className="bg-slate-800 p-3 rounded">
          <p className="text-xs text-slate-400 mb-1">Fragmentation Alerts</p>
          <p className="text-2xl font-bold text-yellow-400">{document.diagnostics?.fragmentation_alerts ?? 0}</p>
        </div>
      </div>

      {/* Section breakdown */}
      <div>
        <h4 className="text-sm font-semibold mb-2">Section Breakdown</h4>
        <div className="space-y-1 text-xs">
          {document.sections?.map((section, i) => (
            <div key={i} className="flex justify-between items-center bg-slate-800 p-2 rounded">
              <span>{section.section_type ?? "unknown"}</span>
              <span className="text-slate-400">
                {section.entries?.length ?? 0} entries • {section.confidence?.toFixed(2)} confidence
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function DiagnosticEntries({ geometry }: { geometry: VisualizationDocument }) {
  const entries = geometry.sections?.flatMap((s) => s.entries ?? []) ?? [];

  return (
    <div>
      <h4 className="text-sm font-semibold mb-3">Entry Breakdown</h4>
      <div className="space-y-2 max-h-96 overflow-y-auto">
        {entries.map((entry, i) => (
          <div key={i} className="bg-slate-800 p-2 rounded text-xs border-l-2 border-blue-500">
            <div className="flex justify-between items-start mb-1">
              <span className="font-semibold">{entry.title ?? "Untitled"}</span>
              <span className="text-slate-400 text-xs">{entry.entry_type}</span>
            </div>
            {entry.metadata?.organization && (
              <p className="text-slate-400">{entry.metadata.organization}</p>
            )}
            {entry.metadata?.dates && <p className="text-slate-400">{entry.metadata.dates}</p>}
            <div className="mt-2 flex gap-2">
              <span className="inline-block px-2 py-1 bg-slate-700 rounded text-xs">
                Conf: {entry.confidence?.toFixed(2)}
              </span>
              {entry.cohesion_score && (
                <span className="inline-block px-2 py-1 bg-slate-700 rounded text-xs">
                  Cohesion: {entry.cohesion_score.toFixed(2)}
                </span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function DiagnosticAmbiguity({ document }: { document: VisualizationDocument }) {
  const ambiguities = document.diagnostics?.ambiguity_clusters ?? [];

  if (ambiguities.length === 0) {
    return (
      <div className="text-center py-8 text-slate-400">
        <p>✓ No ambiguity markers detected</p>
      </div>
    );
  }

  return (
    <div>
      <h4 className="text-sm font-semibold mb-3 text-yellow-400">⚠️ Detected Ambiguities</h4>
      <div className="space-y-2">
        {ambiguities.map((amb, i) => (
          <div key={i} className="bg-slate-800 p-3 rounded border-l-2 border-yellow-500 text-xs">
            <p className="font-semibold">{amb.marker_type ?? "Unknown"}</p>
            <p className="text-slate-300 mt-1">{amb.description}</p>
            <p className="text-slate-400 mt-2">
              Affected: {amb.affected_count} overlays, Confidence impact: {amb.confidence_impact?.toFixed(2) ?? "?"}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
```

---

## PART 6: IMPLEMENTATION PHASES

### Phase 1: Entry Detection + Local Grouping Refinement (Weeks 1-2)

**Goal**: Foundational entry structure in backend

**Backend Tasks**:
1. Create `backend/core/entries/` module with `SemanticEntryCandidate`
2. Implement title detection (typography + lexical signals)
3. Implement metadata extraction (dates, org)
4. Implement basic entry extent scoring
5. Implement bullet group detection
6. Integrate into pipeline (off by default, experimental flag)
7. Export entry data in existing geometry API (parallel structure)

**Frontend Tasks**:
1. Add entry overlay kind to visualization types
2. Update OverlayLayer to support entry rendering (minimal)
3. No UI changes yet (entries rendered as outlines only)

**Tests**:
- 10 test resumes with manual annotations
- Entry boundary F1-score: target 0.70
- Unit tests for title/date detection

**Deliverable**:
- Entries detected and serialized in JSON
- Entry overlays visible in existing UI (outline layer)

---

### Phase 2: Continuation Refinement + Frontend Layer System (Weeks 2-3)

**Goal**: Better region clustering + layered overlay system

**Backend Tasks**:
1. Implement refined continuity scoring with penalty modifiers
2. Implement semantic cohesion scoring
3. Add veto conditions for hard breaks
4. Create `backend/core/sections/cohesion.py` module
5. Update region clustering to use refined scoring
6. Create new API endpoint: `GET /api/debug/semantic/{document_id}` (returns entries + diagnostics)

**Frontend Tasks**:
1. Create overlay hierarchy (5 layers)
2. Implement layer visibility toggle UI
3. Replace full-fill rendering with outline-only rendering
4. Create `OverlayControls` component
5. Update `OverlayLayer` to support layer filtering
6. Implement hover/click interaction
7. Update `Inspector` to show entry structure

**Tests**:
- Region inflation test: average region span should decrease
- Overlay rendering: verify no visual clutter
- Layer toggles: verify correct filtering

**Deliverable**:
- Backend: refined regions + entry diagnostics
- Frontend: clean overlay UI with layer controls

---

### Phase 3: Interaction Model + Debugging Dashboard (Week 3)

**Goal**: Production-ready interaction + observability

**Backend Tasks**:
1. Add confidence thresholds to entry scoring
2. Detect fragmentation events (overlapping entries, split content)
3. Add ambiguity cluster detection
4. Create diagnostic aggregation API

**Frontend Tasks**:
1. Implement semantic interaction model (`useSemanticInteraction` hook)
2. Implement focus mode (double-click)
3. Create inspector refinement (5 tabs: overview, structure, confidence, content, history)
4. Create diagnostics dashboard
5. Add confidence threshold slider to controls

**Integration Tasks**:
1. Update main visualization shell with new components
2. Integrate diagnostics dashboard into right sidebar
3. Add shortcuts (Escape to deselect, etc.)
4. Update documentation

**Tests**:
- End-to-end interaction flow
- Diagnostics accuracy
- Performance (large documents)

**Deliverable**:
- Production-ready frontend with semantic interaction
- Comprehensive debugging dashboard
- Documentation for users

---

## PART 7: IMPLEMENTATION PRIORITIES

### BUILD NOW (Phase 1: Weeks 1-2)

**Highest Leverage**:

1. **Entry Detection Foundation**
   - `SemanticEntryCandidate` model
   - Title/date detection
   - Basic entry extent scoring
   - Bullet grouping
   
   *Why*: Core missing piece. Unblocks all other work. Low risk.

2. **Refined Continuation Scoring**
   - Penalty modifiers (metadata, topic shift, font changes)
   - Veto conditions
   - Update region clustering
   
   *Why*: Reduces region inflation immediately. High impact.

3. **Semantic Cohesion Scoring**
   - Pairwise block scoring
   - Fragmentation detection
   - Cohesion analysis API
   
   *Why*: Enables entry boundary detection. Needed for diagnostics.

---

### BUILD NEXT (Phase 2: Weeks 2-3)

1. **Overlay Hierarchy + Layer System**
   - 5-layer model
   - Layer visibility toggle UI
   - Outline-only rendering
   
   *Why*: Solves visual clutter. Dramatically improves UX.

2. **Semantic Interaction Model**
   - Hover/click interaction
   - Focus mode
   - Inspector refinement
   
   *Why*: Makes UI actually usable. Worth investing in.

3. **Diagnostics Dashboard**
   - Overview tab
   - Entry breakdown
   - Ambiguity inspector
   
   *Why*: Debugging support. Needed for operator confidence.

---

### DO LATER (Post-Phase 3)

1. **Entry Type Classification Refinement**
   - Better experience vs. project detection
   - Education subsegmentation
   - Achievement extraction
   
2. **Advanced Ambiguity Handling**
   - Overlapping entry resolution
   - Multi-page entry handling
   - Ambiguity clustering

3. **Performance Optimizations**
   - Viewport-aware rendering
   - Large document handling (50+ pages)
   - Real-time re-analysis

4. **Frontend Polish**
   - Dark/light mode toggle
   - Keyboard shortcuts
   - Export diagnostics to PDF
   - Undo/redo for interactive corrections

---

### AVOID (Out of Scope)

- ❌ LLM-based semantic understanding (architecture says no)
- ❌ Graph-based section decomposition (too complex)
- ❌ Full UI redesign (preserve current patterns)
- ❌ Real-time document upload processing (too much scope)
- ❌ Multi-document comparison UI (do later)
- ❌ Automatic section type correction (keep explainable)

---

## PART 8: ENGINEERING CONSTRAINTS

### Must Remain

**Deterministic First**:
- All grouping decisions must be reproducible
- Scores must be computable from geometry alone
- No hidden state or randomness

**Explainable**:
- Reason codes must exist for all decisions
- Ambiguity markers must be documented
- Confidence must be justified

**Replayable**:
- All stages must be serializable
- Replay system must work for entry detection
- Artifacts must capture all decision points

**Frontend Compatible**:
- JSON serialization of entries
- Existing API patterns (REST, no streaming)
- React-compatible (no heavy frameworks)

**Incrementally Evolvable**:
- Entry detection can be disabled
- Refinements must not break existing features
- Backward compatibility for API responses

---

### Must NOT Introduce

- ❌ **Graph Systems**: No dependency graphs, no node/edge abstractions
- ❌ **Ontology Systems**: No semantic type hierarchies, no RDF/OWL
- ❌ **LLM-Native Parsing**: No prompt-driven extraction
- ❌ **VLM-First Architecture**: No image-based semantic understanding
- ❌ **Giant Frontend Rewrites**: Extend existing components, don't replace
- ❌ **Research Abstractions**: Keep code operational and debuggable

---

## PART 9: MEASURABLE SUCCESS CRITERIA

### Phase 1 Success

**Backend**:
- Entry boundary detection F1-score ≥ 0.70 on 20-resume test set
- Average region span reduced by 20% vs. current baseline
- No regressions in existing section detection

**Frontend**:
- Entry overlays render without visual clutter
- Entry data serializes correctly in API response

### Phase 2 Success

**Backend**:
- Region inflation down by 35% total (from start)
- Cohesion scores correlate with manual fragmentation annotations
- Ambiguity markers detected in 80%+ of edge cases

**Frontend**:
- Layer toggles work smoothly (no performance impact)
- Overlay rendering 40%+ faster with outline-only mode
- Inspector shows entry structure correctly

### Phase 3 Success

**Backend**:
- Diagnostic accuracy ≥ 85% (false positive/negative rate)
- End-to-end pipeline latency < 2s for typical resume

**Frontend**:
- Focus mode works smoothly (no jank)
- Diagnostics dashboard provides actionable information
- Users can debug ambiguities independently

**Operational**:
- 0 production incidents related to entry detection
- Operator confidence in output ≥ 4/5

---

## PART 10: RISK MITIGATION

### Risk 1: Entry Detection Too Aggressive (Over-Segmentation)

**Mitigation**:
- Start with high confidence threshold (0.8+)
- Default to off, enable experimentally
- Manual validation on 50+ resumes before enabling by default

### Risk 2: Frontend Performance Degradation

**Mitigation**:
- Profile rendering with large overlay counts
- Lazy-render entries only when visible
- Use React.memo for overlay components

### Risk 3: Ambiguity Handling Creates False Positives

**Mitigation**:
- Extensive unit tests for ambiguity detection
- Conservative thresholds (prefer no alert vs. false alert)
- Manual review before shipping

### Risk 4: Breaking Changes to Existing API

**Mitigation**:
- Keep existing endpoints backward compatible
- Add new fields as optional
- Version geometry response (v1 vs. v2)

---

## PART 11: NEXT IMMEDIATE ACTIONS

**This Week**:
1. Create `backend/core/entries/` module structure
2. Implement `SemanticEntryCandidate` dataclass
3. Implement title detection (typography signals)
4. Write unit tests (5 test cases for each signal)
5. Create PR for code review

**Next Week**:
1. Implement metadata extraction (dates, org)
2. Implement basic entry extent scoring
3. Integrate into pipeline (experimental flag)
4. Test on 10-resume dataset
5. Create another PR for review

**Week 3**:
1. Implement continuation refinement
2. Update region clustering
3. Create semantic visualization API
4. Frontend layer system
5. Code review + merge

---

## Conclusion

This roadmap is **implementation-focused**, not theoretical. It preserves the deterministic-first architecture while addressing real production problems:

- **Region inflation** → Entry detection + continuation refinement
- **Frontend clutter** → Layer system + outline rendering
- **Difficult debugging** → Diagnostics dashboard + inspector improvements

Success criteria are measurable. Risks are identified. Scope is bounded. Timeline is realistic.

**Next step**: Begin Phase 1 (entry detection foundation).
