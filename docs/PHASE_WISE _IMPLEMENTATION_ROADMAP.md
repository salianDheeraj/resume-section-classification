# Phase 1 Implementation Roadmap: Entry Detection & Assembly

**Status**: Week 2 Core Complete (Assembly Engine + Tests ✓), Remaining Tasks Detailed Below  
**Target**: Week 2-3 completion with F1-score ≥ 0.65 on 10+ resumes  
**Total Effort**: ~60-80 hours (2.5 weeks)

---

## PHASE 1: WEEK 2 (Remaining Tasks)

### Task 2.1: OwnershipCandidateEngine (200-250 lines)

**File**: `backend/core/entries/ownership.py`  
**Purpose**: Map blocks to entries using 5-signal scoring system  
**Depends On**: `assembly.py` (SemanticEntryCandidate), `roles.py` (role_candidates)

**Implementation Details**:

```
Class: OwnershipCandidateEngine
├── __init__(blocks, semantic_entries)
├── compute_ownership() → list[OwnershipCandidate]
├── _score_position(block_idx, entry_start, entry_end) → float [0-1]
├── _score_semantic(block, entry_roles) → float [0-1] 
├── _score_typography(block, entry_blocks) → float [0-1]
├── _score_structure(block, entry_blocks) → float [0-1]
└── _score_temporal(block, entry_dates) → float [0-1]

Signal Weights:
- Position: 0.20 (distance-based decay from entry anchor)
- Semantic: 0.30 (lexical similarity, keyword overlap with entry roles)
- Typography: 0.20 (font consistency with entry blocks)
- Structure: 0.20 (indentation, alignment match)
- Temporal: 0.10 (date range overlap for dated entries)

Output: list[OwnershipCandidate] where each has:
  - block_id, entry_id
  - ownership_confidence (0-1, weighted average of 5 signals)
  - Breakdown: position_score, semantic_score, typography_score, structural_score
  - ambiguity_markers (if multiple entries compete for block)
```

**Algorithm (per block)**:
1. For each entry in semantic_entries
2. Calculate 5 signals independently (pure functions, no side effects)
3. Weighted sum: (0.20×pos + 0.30×sem + 0.20×typ + 0.20×str + 0.10×tem)
4. Pick entry with max ownership_confidence
5. Mark ambiguous if top 2 entries differ by <0.15

**Tests** (in `backend/core/entries/tests/test_ownership.py`, 8-10 test cases):
- `test_position_score_decay`: Block distance from entry anchor
- `test_semantic_score_keyword_overlap`: Matching entry keywords in block text
- `test_typography_score_font_consistency`: Font size alignment
- `test_structure_score_indentation`: Indentation pattern matching
- `test_temporal_score_date_overlap`: Date range overlap detection
- `test_compute_ownership_single_entry`: One entry, multiple blocks
- `test_compute_ownership_multiple_entries`: Blocks correctly assigned to entries
- `test_ambiguity_detection`: Blocks with competing entries marked ambiguous
- `test_edge_case_empty_entries`: Graceful handling of no entries

**Integration Points**:
- Called from `SemanticBuilder` or new `EntryPipeline` class
- Input: list[Block], list[SemanticEntryCandidate] from assembly engine
- Output: dict[block_id → OwnershipCandidate] (ownership map)

---

### Task 2.2: Debug Endpoint (`/api/debug/entries`)

**File**: `backend/api/routes/debug.py` (add new route to existing file or create endpoints/debug.py)  
**Purpose**: Expose entry assembly for frontend visualization + debugging

**Route Definition**:
```
GET /api/debug/entries/{document_id}
Query Params:
  - min_confidence: float = 0.5 (filter low-confidence entries)
  - include_ownership: bool = true (include block ownership map)
  - include_ambiguities: bool = true (include ambiguity markers)

Response: 200 OK
{
  "document_id": "doc_123",
  "total_entries": 12,
  "entries": [
    {
      "entry_id": "entry_0",
      "section_id": "section_0",
      "entry_type": "experience",
      "start_block_index": 5,
      "end_block_index": 12,
      "overall_confidence": 0.82,
      "boundary_confidence": 0.78,
      "coherence_score": 0.85,
      "organization_roles": [...],
      "role_title_roles": [...],
      "date_range_roles": [...],
      "bullet_roles": [...],
      "block_ownership": {"5": 0.9, "6": 0.85, ...},
      "ambiguity_markers": [],
      "reason_codes": []
    }
  ],
  "diagnostics": {
    "avg_entry_confidence": 0.76,
    "fragmentation_score": 0.12,
    "ambiguous_entries": 1,
    "weak_entries": 3
  }
}
```

**Implementation**:
1. Parse document_id from route
2. Retrieve document from storage
3. Extract blocks and run role detection (reuse `assemble_role_candidates()`)
4. Run assembly engine: `EntryAssemblyEngine(blocks, role_candidates).assemble()`
5. Compute ownership: `OwnershipCandidateEngine(...).compute_ownership()`
6. Filter by min_confidence if specified
7. Serialize SemanticEntryCandidate to JSON (handle Pydantic models)
8. Return with diagnostics

**Tests** (in `backend/api/tests/test_debug_routes.py`):
- `test_get_entries_success`: Valid document_id returns 200 with entries
- `test_get_entries_filtering`: min_confidence filters correctly
- `test_get_entries_diagnostics`: Diagnostics calculated correctly
- `test_get_entries_not_found`: Invalid document_id returns 404
- `test_get_entries_without_ownership`: Exclude ownership when param=false

---

### Task 2.3: Frontend Entry Overlay Component

**File**: `frontend/components/entry-overlay.tsx`  
**Purpose**: Render entry boundaries as outlines (not fills) on resume page

**Component Structure**:
```
<EntryOverlay
  entries={SemanticEntryCandidate[]}
  blocks={Block[]}
  selectedEntryId={string | null}
  onEntryHover={(entryId) => void}
  onEntryClick={(entryId) => void}
  minConfidence={number}
/>

Rendering Logic:
1. For each entry, compute bounding box from block bounds
2. Render SVG <rect> outline (not fill)
3. Add entry label (name, dates) at top-left corner
4. Opacity: 0.6 normal, 1.0 on hover
5. Color: gradient based on confidence (red <0.5, yellow 0.5-0.7, green >0.7)
6. Border: 2px, color matches entry type (blue=exp, green=edu, purple=project)
7. On hover: show label, increase opacity
8. On click: select, pass to parent (show details in inspector)
```

**Integration Points**:
- Parent: `frontend/components/resume-viewer.tsx` or new `semantic-visualizer.tsx`
- Data Source: Fetch from `/api/debug/entries/{docId}` on load
- State Management: Use React context or parent component state
- Layer: Add as Layer 2 (Entries) in overlay hierarchy

**Props & State**:
```
Props:
- entries: SemanticEntryCandidate[]
- blocks: Block[]
- selectedEntryId?: string
- minConfidence?: number (default 0.5)
- onEntryHover?: (entryId) => void
- onEntryClick?: (entryId) => void

State (in parent):
- selectedEntry: SemanticEntryCandidate | null
- hoveredEntry: string | null
- filterMinConfidence: number

Effects:
- When selectedEntryId changes, update Inspector with entry details
- When entries array changes, re-render all outlines
```

**Styling** (in `frontend/components/entry-overlay.module.css` or Tailwind):
- Entry outline: stroke-width 2px, stroke-dasharray none
- Anchor point (circle at title block): radius 4px, fill match entry color
- Label text: font-size 12px, opacity 0.8, background #fff with 0.8 alpha
- Hover state: stroke-width 3px, opacity 1.0
- Selected state: stroke glow effect, add shadow

**Tests** (in `frontend/components/__tests__/entry-overlay.test.tsx`):
- `test_renders_all_entries`: All entries have visible outlines
- `test_hover_changes_opacity`: Hover increases opacity
- `test_click_calls_handler`: Click fires onEntryClick callback
- `test_confidence_coloring`: Colors match confidence thresholds
- `test_label_positioning`: Labels at top-left of entry bbox
- `test_filters_by_min_confidence`: Low-confidence entries hidden

---

## PHASE 1: WEEK 3 (Advanced Refinement)

### Task 3.1: ContinuationStabilizer (150-200 lines)

**File**: `backend/core/entries/stabilizer.py`  
**Purpose**: Post-process entry boundaries to reduce fragmentation and false splits

**Class Structure**:
```
Class: ContinuationStabilizer
├── __init__(entries, blocks, role_candidates)
├── stabilize() → list[SemanticEntryCandidate]
├── _merge_weak_entries() → list[SemanticEntryCandidate]
├── _split_oversized_entries() → list[SemanticEntryCandidate]
├── _detect_false_boundaries() → list[bool]
└── _compute_merge_cost(entry1, entry2) → float [0-1]

Algorithms:

1. Merge Weak Entries (confidence < 0.55):
   - Find adjacent entries with low confidence
   - Check merge cost: lexical similarity + gap size + metadata continuity
   - Merge if cost < 0.4 (conservative threshold)
   
2. Split Oversized Entries (height > 350 points):
   - Find gaps in bullet density
   - Detect topic shifts (keyword change in roles)
   - Split at gap if coherence drop > 0.3
   
3. False Boundary Detection:
   - Check if boundary is caused by small gap (< 15pt)
   - Check if metadata present on both sides (false split)
   - Merge if confidence recovered by >0.2

Output: list[SemanticEntryCandidate] with stabilized boundaries
```

**Tests** (in `backend/core/entries/tests/test_stabilizer.py`, 6-8 cases):
- `test_merge_weak_adjacent_entries`: Merges adjacent low-confidence entries
- `test_no_merge_unrelated`: Won't merge entries with different metadata
- `test_split_oversized_entries`: Splits entries exceeding max height
- `test_detect_false_boundaries`: Identifies and fixes false splits
- `test_preserve_high_confidence`: Doesn't modify confident entries
- `test_merge_cost_calculation`: Cost reflects similarity + structure
- `test_edge_case_no_changes_needed`: Handles already-stable entries

**Integration**:
- Called after `EntryAssemblyEngine.assemble()` completes
- Input: list[SemanticEntryCandidate]
- Output: refined list[SemanticEntryCandidate]
- Used in: `EntryPipeline` orchestrator

---

### Task 3.2: SemanticCohesionScorer (200-250 lines)

**File**: `backend/core/entries/cohesion.py`  
**Purpose**: Compute per-entry semantic coherence using 6 signals

**Class Structure**:
```
Class: SemanticCohesionScorer
├── __init__(entries, blocks)
├── compute_all_scores() → dict[entry_id → float]
├── _score_lexical_coherence(entry) → float [0-1]
├── _score_temporal_continuity(entry) → float [0-1]
├── _score_typography_consistency(entry) → float [0-1]
├── _score_bullet_structure(entry) → float [0-1]
├── _score_metadata_alignment(entry) → float [0-1]
└── _score_density_progression(entry) → float [0-1]

Signal Definitions:

1. Lexical Coherence (0.15 weight):
   - Compute TF-IDF vocabulary overlap across blocks
   - High if blocks share domain keywords (e.g., "Python", "Backend")
   - Low if blocks have unrelated terms
   
2. Temporal Continuity (0.20 weight):
   - Check if date ranges form continuous timeline
   - Flag if gaps or overlaps detected
   - High if single date range
   
3. Typography Consistency (0.15 weight):
   - Font size variance across entry blocks
   - Indentation alignment (bullets should be consistent)
   - Bold/italic patterns
   
4. Bullet Structure (0.20 weight):
   - Count bullets vs. non-bullets
   - Check grouping (gaps between groups)
   - High if well-organized (many bullets, clear groups)
   
5. Metadata Alignment (0.15 weight):
   - Organization + Title + Date presence
   - Positional expectations (org near title, dates before bullets)
   - High if all 3 metadata present and positioned correctly
   
6. Density Progression (0.15 weight):
   - Block-level density progression (should not decrease abruptly)
   - Detects inserted text or content shifts
   - High if smooth progression

Weighted Formula:
  coherence = 0.15×lex + 0.20×temp + 0.15×typ + 0.20×bullet + 0.15×meta + 0.15×dens

Output: Per-entry score updated into SemanticEntryCandidate.coherence_score
```

**Tests** (in `backend/core/entries/tests/test_cohesion.py`, 8-10 cases):
- `test_lexical_coherence_high_overlap`: High score when vocabulary matches
- `test_lexical_coherence_low_overlap`: Low score when vocabularies differ
- `test_temporal_continuity_single_date`: High score for single date range
- `test_temporal_continuity_gaps`: Low score for date range gaps
- `test_typography_consistency_alignment`: High score for aligned fonts
- `test_typography_consistency_misaligned`: Low score for font mismatches
- `test_bullet_structure_well_organized`: High score for organized bullets
- `test_metadata_alignment_complete`: High score when metadata present
- `test_metadata_alignment_missing`: Low score when metadata absent
- `test_density_progression_smooth`: High score for smooth density

**Integration**:
- Called after `ContinuationStabilizer` in pipeline
- Updates `coherence_score` field in SemanticEntryCandidate
- Used for filtering low-coherence entries in frontend component

---

### Task 3.3: EntryPipeline Orchestrator (100-150 lines)

**File**: `backend/core/entries/pipeline.py`  
**Purpose**: Orchestrate Week 2-3 components into unified pipeline

**Class Structure**:
```
Class: EntryPipeline
├── __init__(blocks, document_id)
├── run() → dict with entries, ownership, diagnostics
├── _extract_roles()
├── _assemble_entries()
├── _compute_ownership()
├── _stabilize_entries()
├── _score_coherence()
└── _compute_diagnostics() → dict

Execution Order:
1. Extract roles: assemble_role_candidates(blocks)
2. Assemble entries: EntryAssemblyEngine(blocks, roles).assemble()
3. Compute ownership: OwnershipCandidateEngine(...).compute_ownership()
4. Stabilize: ContinuationStabilizer(...).stabilize()
5. Score cohesion: SemanticCohesionScorer(...).compute_all_scores()
6. Compute diagnostics: avg_confidence, fragmentation, ambiguities

Output:
{
  "entries": list[SemanticEntryCandidate],
  "ownership": dict[block_id → OwnershipCandidate],
  "diagnostics": {
    "total_entries": int,
    "avg_confidence": float,
    "fragmentation_score": float [0-1],
    "ambiguous_blocks": int,
    "weak_entries": int
  }
}
```

**Tests** (in `backend/core/entries/tests/test_pipeline.py`):
- `test_pipeline_end_to_end`: Runs full pipeline without errors
- `test_pipeline_output_structure`: Output has all required fields
- `test_pipeline_diagnostics_calculated`: Diagnostics are populated
- `test_pipeline_on_real_resume`: Runs on sample resume, returns reasonable entries

---

## PHASE 1: INTEGRATION & VALIDATION

### Task 4.1: Integration Tests (20-30 test cases)

**File**: `backend/core/entries/tests/test_integration.py`  
**Purpose**: End-to-end validation on realistic resume data

**Test Fixtures**:
- `sample_resume_blocks()`: ~40 blocks, 3 experience entries, 2 education
- `complex_resume_blocks()`: ~80 blocks, 7 entries, multi-section
- `edge_case_resume_blocks()`: overlapping dates, fragments, odd formatting

**Test Cases**:
1. `test_simple_resume_entry_detection`: 3 entries detected in typical resume
2. `test_complex_resume_multiple_entries`: 7 entries detected correctly
3. `test_edge_case_overlapping_dates`: Handles date range overlaps
4. `test_edge_case_fragmented_bullets`: Reassembles scattered bullet groups
5. `test_confidence_scores_reasonable`: All scores 0-1, avg > 0.6
6. `test_no_regressions_in_sections`: Section detection unchanged
7. `test_ownership_maps_all_blocks`: Every block assigned to entry
8. `test_ambiguity_markers_populated`: Weak entries marked
9. `test_pipeline_performance`: Runs <100ms for 50-block document
10. `test_api_endpoint_returns_entries`: `/api/debug/entries/{id}` returns 200

---

### Task 4.2: Validation on 10-Resume Dataset

**Data Source**: Use existing Resumes_PDF_Dataset  
**Manual Annotation**: 2-3 resumes with ground truth entry boundaries (CSV format)

**Validation Protocol**:
1. Pick 10 diverse resumes from dataset
2. Run `EntryPipeline` on each
3. Extract predicted boundaries
4. Compare against manual annotations (if available)
5. Compute precision, recall, F1-score
6. Log ambiguity markers, weak entries
7. Report fragmentation score distribution

**Success Criteria**:
- **F1-score ≥ 0.65** (primary metric, block-level)
- **Precision ≥ 0.70** (don't over-split)
- **Recall ≥ 0.60** (don't miss entries)
- **Fragmentation < 0.25** (low fragmentation)
- **Zero regressions** in existing section detection

**Measurement**:
```python
# Pseudo-code
predicted_entries = EntryPipeline(blocks).run()
manual_boundaries = load_gold_standard("resume_001.csv")
metrics = compute_boundary_metrics(predicted_entries, manual_boundaries)
# metrics: {"precision": 0.72, "recall": 0.68, "f1": 0.70, "fragmentation": 0.18}
```

---

## PHASE 1: PRODUCTION READINESS

### Task 5.1: Module Documentation

**File**: `backend/core/entries/README.md`  
**Contents**:
- Purpose: Entry-level semantic detection
- Architecture diagram: blocks → roles → entries → ownership → cohesion
- Algorithm overview (5-phase assembly, 5-signal ownership, 6-signal coherence)
- Usage examples (import, run pipeline)
- Configuration options (confidence thresholds, max entry height)
- Known limitations (heuristic-based, deterministic)
- Test coverage report

---

### Task 5.2: Error Handling & Edge Cases

**Scenarios**:
1. Empty document (0 blocks) → Return empty entries
2. No role candidates → Return no entries
3. Single-block entry → Valid, just no bullets
4. Very large entry (1000+ points) → Split or flag ambiguity
5. Overlapping entries (shouldn't happen, but log if detected)
6. Missing metadata (org/title/date) → Mark ambiguity, don't fail

**Implementation**:
- Add try-except in pipeline with informative error logging
- Return partial results on minor errors (log warning)
- Fail explicitly on critical errors (invalid block structure)
- All error paths tested

---

## TESTING SUMMARY

| Component | Unit Tests | Integration | Edge Cases | Coverage Target |
|-----------|-----------|-------------|-----------|-----------------|
| Roles (Week 1) | 28 | ✓ | ✓ | 95%+ |
| Assembly (Week 2) | 13 | ✓ | ✓ | 90%+ |
| Ownership (Week 2) | 8-10 | Pending | Pending | 85%+ |
| Stabilizer (Week 3) | 6-8 | Pending | Pending | 80%+ |
| Cohesion (Week 3) | 8-10 | Pending | Pending | 80%+ |
| Pipeline (Week 3) | 4 | Pending | Pending | 75%+ |
| **Total** | **40-50** | **+10** | **+10** | **85%+** |

---

## DEPENDENCIES & BLOCKING ISSUES

**Completed** ✓:
- [x] Role detection (Week 1)
- [x] Entry assembly engine (Week 2)
- [x] Test infrastructure

**Blocking Next Phase**:
- [ ] OwnershipCandidateEngine must complete before debug endpoint
- [ ] Debug endpoint must work before frontend component
- [ ] Assembly + Ownership must pass before stabilizer

**Non-Blocking Parallel**:
- [ ] Frontend overlay component (depends on debug API, not code)
- [ ] Documentation (can write in parallel)

---

## SUCCESS CRITERIA: PHASE 1 COMPLETE

All of the following must be true:

1. **Code Quality**
   - All code follows existing patterns (Pydantic, deterministic, no randomness)
   - 85%+ test coverage on backend
   - Zero Pydantic validation errors
   - All imports resolve correctly

2. **Functionality**
   - 13 assembly tests passing ✓
   - 40-50 total backend tests passing (roles + assembly + new)
   - 10-resume validation with F1 ≥ 0.65
   - Zero regressions in section detection

3. **API & Frontend**
   - `/api/debug/entries/{id}` returns valid JSON
   - Frontend overlay renders entry outlines correctly
   - Hover/click interactions work smoothly

4. **Documentation**
   - Module README with architecture diagram
   - Inline code comments for complex logic
   - ADR updated with entry detection decisions

5. **Performance**
   - Pipeline runs <100ms on 50-block document
   - Frontend renders 20+ entries without lag
   - No memory leaks in Python or React

---

## RECOMMENDED IMPLEMENTATION ORDER

**For Next Engineer**:
1. Start with Task 2.1 (OwnershipCandidateEngine)
   - Relatively self-contained
   - Builds on existing assembly engine
   - 8-10 tests provide quick validation
   
2. Then Task 2.2 (Debug Endpoint)
   - Depends on ownership engine
   - Quick to wire up once ownership works
   - Enables frontend work
   
3. Parallel: Task 2.3 (Frontend Overlay)
   - Can develop in parallel with endpoint
   - Unblocked once endpoint returns data
   
4. Then Task 3.1 (ContinuationStabilizer)
   - Builds on assembly + ownership
   - Improves entry quality
   
5. Then Task 3.2 (SemanticCohesionScorer)
   - Final refinement layer
   - Low priority for MVP
   
6. Then Task 3.3 (EntryPipeline)
   - Orchestrates all components
   - Simpler once parts complete
   
7. Finally: Integration & Validation (Task 4)
   - Data-driven validation
   - Measure success criteria

---

## Key Files Reference

| File | Purpose | Status |
|------|---------|--------|
| `backend/core/entries/roles.py` | Role detection | ✓ Complete |
| `backend/core/entries/models.py` | Data models | ✓ Complete |
| `backend/core/entries/assembly.py` | Entry assembly | ✓ Complete |
| `backend/core/entries/ownership.py` | Block ownership | ⏳ TODO |
| `backend/core/entries/stabilizer.py` | Boundary refinement | ⏳ TODO |
| `backend/core/entries/cohesion.py` | Coherence scoring | ⏳ TODO |
| `backend/core/entries/pipeline.py` | Orchestrator | ⏳ TODO |
| `backend/api/routes/debug.py` | Debug endpoint | ⏳ TODO |
| `frontend/components/entry-overlay.tsx` | Entry visualization | ⏳ TODO |
| `backend/core/entries/tests/` | All tests | ✓ + ⏳ Partial |

---

**Document Version**: 1.0  
**Last Updated**: 2026-05-20  
**Next Review**: After Week 2 completion
