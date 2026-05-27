# LOCAL ASSEMBLY PHASE: Implementation Cheat Sheet

Quick reference for Phase 1-2 implementation.

---

## Module Structure

```
backend/core/entries/
  ├── __init__.py
  ├── models.py              # Data models
  │   ├── EntryBoundaryCandidate
  │   ├── OwnershipCandidate
  │   ├── RoleCandidate
  │   ├── SemanticEntryCandidate
  │   └── ContinuationAnalysis
  ├── assembly.py            # EntryAssemblyEngine
  ├── ownership.py           # OwnershipCandidateEngine
  ├── roles.py               # RoleDetectionEngine
  ├── continuation.py        # ContinuationStabilizer + LocalPropagationEngine
  ├── scoring.py             # Scoring functions
  ├── debugging.py           # Debug artifacts
  └── tests/
      ├── test_assembly.py
      ├── test_ownership.py
      ├── test_roles.py
      ├── test_continuation.py
      └── test_integration.py
```

---

## Phase 1 Checklist (Weeks 1-3)

### Week 1: Models + EntryAssemblyEngine

- [ ] Create `backend/core/entries/` directory
- [ ] Implement `EntryBoundaryCandidate` model
  - Fields: entry_id, section_id, start/end indices, bbox, confidence
  - Methods: to_dict(), from_dict()
- [ ] Implement `RoleCandidate` model
  - Fields: role_id, role_type, text, confidence, reasoning_signals
- [ ] Implement `EntryAssemblyEngine`
  - Method: `assemble_entries(section: Section) → list[EntryBoundaryCandidate]`
  - Internal: `_find_entry_anchors()`, `_extend_entry()`, `_score_boundary()`
- [ ] Write tests for EntryAssemblyEngine
  - 5 test resumes with known entries
  - Test title detection accuracy
  - Test boundary scoring

**Deliverable**: Basic entry boundaries detected on test data

### Week 2: Ownership + Roles

- [ ] Implement `OwnershipCandidate` model
- [ ] Implement `OwnershipCandidateEngine`
  - Method: `generate_ownership_candidates() → list[OwnershipCandidate]`
  - Signals: position, semantic, typography, structure, temporal
- [ ] Implement `RoleDetectionEngine`
  - Method: `detect_roles() → list[RoleCandidate]`
  - Patterns: DATE, ORGANIZATION, ROLE_TITLE, LOCATION, BULLET
- [ ] Write tests
  - Role pattern matching
  - Ownership scoring
- [ ] Test on 10 diverse resumes
  - Manual validation of boundaries
  - Manual validation of extracted roles

**Deliverable**: Entry boundaries + roles detected

### Week 3: Integration + Testing

- [ ] Implement `SemanticEntryCandidate` factory
  - Combine assembly, ownership, roles into single model
- [ ] Create pipeline stage: `EntryAssemblyStage`
  - Integrate into main pipeline (experimental flag)
  - Off by default, enable with `--enable-entry-assembly`
- [ ] Comprehensive testing
  - Unit tests for each engine
  - Integration tests end-to-end
  - Regression tests (section detection unchanged)
- [ ] Document APIs

**Deliverable**: Phase 1 complete, ready for Phase 2

---

## Key Scoring Formulas

### Block Ownership Confidence (0-1)

```python
# Weighted average
position_score = decay(distance_to_anchor, max_distance=200)
semantic_score = lexical_overlap(block.text, other_entry_blocks)
typography_score = 1 - abs(block.font_size / anchor.font_size - 0.8)
structural_score = indent_alignment + bullet_presence
temporal_score = date_coherence(block, entry_dates)

confidence = (
    0.2 * position_score +
    0.3 * semantic_score +
    0.2 * typography_score +
    0.2 * structural_score +
    0.1 * temporal_score
)
```

### Entry Boundary Confidence (0-1)

```python
# How certain are the boundaries correct?
start_gap_score = gap_above_entry > 25pt ? 1.0 : 0.0
end_gap_score = gap_below_entry > 50pt ? 1.0 : 0.0
internal_coherence = mean([block_ownership_scores])

boundary_confidence = (
    0.3 * start_gap_score +
    0.3 * end_gap_score +
    0.4 * internal_coherence
)
```

### Entry Overall Confidence (0-1)

```python
scores = [
    boundary_confidence,
    internal_coherence_score,
    continuation_confidence,
    mean(ownership_confidences),
    1 - (ambiguity_count * 0.1),
]
overall = mean(scores)
```

---

## Role Pattern Library (Phase 1)

```python
ROLE_PATTERNS = {
    "DATE_RANGE": {
        "regex": [
            r"\d{4}\s*[-–]\s*\d{4}",  # 2020 - 2023
            r"\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}",  # 1/2020-3/2023
            r"present|current|ongoing",
        ]
    },
    "ORGANIZATION": {
        "keywords": [
            "google", "microsoft", "apple", "amazon", "meta",
            "university", "college", "institute", "school",
        ],
        "regex": [
            r"(?:\b(?:Inc|LLC|Corp|Ltd)\b)",  # Generic org suffix
        ]
    },
    "ROLE_TITLE": {
        "keywords": [
            "engineer", "manager", "developer", "architect",
            "senior", "principal", "lead",
            "bachelor", "master", "phd",
        ]
    },
    "BULLET": {
        "regex": [
            r"^[•\-\*→]\s+",  # Bullet markers
            r"^\d+\.\s+",  # Numbered items
        ]
    },
}
```

**Phase 2**: Add typography patterns, context boosting, conflict resolution

---

## Testing Data

### Test Resume Profiles (10 minimum)

1. **Simple Experience** (2 jobs, clear boundaries)
2. **Complex Experience** (4 jobs, varying formats)
3. **Multi-page Experience** (3 jobs spanning pages)
4. **Education Only** (4 degrees, clear format)
5. **Mixed Sections** (2 jobs, 2 degrees, projects)
6. **Minimal** (1 job, minimal metadata)
7. **Complex Formatting** (bullets, indents, columns)
8. **Short Entries** (5+ jobs, each 1-2 lines)
9. **Long Entries** (2 jobs, each 1+ pages)
10. **Ambiguous** (unclear boundaries, merged content)

### Validation Metrics

- **Boundary F1-score**: TP / (TP + 0.5*(FP+FN))
- **Role Extraction Accuracy**: % roles correctly detected
- **Ownership Precision**: % blocks correctly assigned
- **No Regressions**: Section detection F1 unchanged (± 0.02)

---

## Debugging Checklist

**Entry Too Large (Over-merging)**
- Check: Continuation scores between blocks
- Check: Veto rules firing (should break)
- Check: Penalty modifiers applied
- Fix: Adjust veto rules or penalty values

**Entry Too Small (Under-segmentation)**
- Check: Boundaries too aggressive
- Check: Ownership scores too low
- Fix: Relax boundary confidence threshold

**Role Detection Failing**
- Check: Pattern library covers case
- Check: Pattern confidence threshold
- Fix: Add new pattern or adjust threshold

**Ambiguity Markers Too Many**
- Check: Continuation quality
- Check: Propagation convergence
- Fix: Adjust propagation parameters

---

## Key Configuration Parameters (Tuning Points)

### Phase 1 (Conservative)

```python
# EntryAssemblyEngine
MAX_ENTRY_HEIGHT = 300.0  # Points
MIN_BOUNDARY_GAP = 25.0   # Points
BOUNDARY_CONFIDENCE_THRESHOLD = 0.6

# OwnershipCandidateEngine
MAX_OWNERSHIP_DISTANCE = 200.0  # Points
MIN_OWNERSHIP_CONFIDENCE = 0.3

# RoleDetectionEngine
MIN_ROLE_SCORE = 0.5
PATTERN_CONFIDENCE_THRESHOLD = 0.6

# Continuation
VETO_RULES_ENABLED = True
PENALTY_MODIFIERS_ENABLED = False  # Phase 2
PROPAGATION_ENABLED = False  # Phase 2
```

### Phase 2 (Refined)

```python
# Enable stabilization
PENALTY_MODIFIERS_ENABLED = True
PROPAGATION_ENABLED = True

# LocalPropagationEngine
MAX_PROPAGATION_DISTANCE = 200.0
MAX_ITERATIONS = 3
CONFIDENCE_DECAY = 0.85
AMBIGUITY_THRESHOLD = 0.5
CONVERGENCE_THRESHOLD = 0.05
```

---

## Common Pitfalls to Avoid

❌ **Over-engineering title detection**  
→ Start simple (font size + bold), add patterns incrementally

❌ **Making ownership too permissive**  
→ Start with high threshold (0.7+), lower if too fragmented

❌ **Implementing global propagation**  
→ Keep local (max 200pt, max 3 iterations)

❌ **Hiding ambiguities**  
→ Always preserve ambiguity_markers explicitly

❌ **No regression testing**  
→ Validate section detection unchanged

---

## Phase 1 → Phase 2 Transition

**Before Phase 2**, ensure:
- [ ] Entry F1-score ≥ 0.65 on validation set
- [ ] All 10 test resumes produce valid entries
- [ ] 0 regressions in section detection
- [ ] Code reviewed + merged to main
- [ ] Documentation complete

**Phase 2 adds**:
- [ ] ContinuationStabilizer (veto + penalties)
- [ ] LocalPropagationEngine (bounded propagation)
- [ ] Frontend entry inspector
- [ ] Debugging artifacts

---

## Git Commit Strategy

**Phase 1 commits** (small, reviewable):

1. `feat: add entry models (EntryBoundaryCandidate, RoleCandidate)`
2. `feat: implement EntryAssemblyEngine (boundary detection)`
3. `feat: add unit tests for entry assembly`
4. `feat: implement OwnershipCandidateEngine`
5. `feat: implement RoleDetectionEngine with pattern library`
6. `feat: add SemanticEntryCandidate factory`
7. `feat: integrate entry assembly into pipeline (experimental flag)`
8. `test: comprehensive integration tests for entry detection`

Each commit should:
- Include tests
- Pass linting
- Document changes
- Be reviewable in < 20 min

---

## API Integration Points

### Add to PipelineContext

```python
@dataclass
class PipelineContext:
    # ... existing fields
    
    # NEW: Entry assembly config
    enable_entry_assembly: bool = False  # Feature flag
    entry_assembly_confidence_threshold: float = 0.6
```

### Add to Document Model

```python
@dataclass
class Document:
    # ... existing fields
    
    # NEW: Entry candidates
    semantic_entries: list[SemanticEntryCandidate] = Field(default_factory=list)
```

### Add Pipeline Stage

```python
# In backend/core/pipeline.py

pipeline_stages = [
    # ... existing stages
    
    # NEW (Phase 1)
    EntryAssemblyStage(enabled=context.enable_entry_assembly),
    
    # ... remaining stages
]
```

---

## Testing Commands

```bash
# Unit tests
pytest backend/core/entries/tests/ -v

# Integration tests
pytest backend/core/entries/tests/test_integration.py -v

# With coverage
pytest backend/core/entries/tests/ --cov=backend.core.entries

# Single test case
pytest backend/core/entries/tests/test_assembly.py::test_title_detection -v

# Test on specific resume
pytest -v -k "complex_experience"
```

---

## Validation Workflow

1. **Manual**: Open 5 test resumes in debug UI
2. **Visual**: Check entry overlays are correct
3. **Inspect**: Click entries, check extracted roles
4. **Quantitative**: Run metrics on 10 resumes
5. **Regression**: Verify section detection unchanged
6. **Edge Cases**: Test ambiguous resumes
7. **Performance**: Measure latency (target: < 1s per resume)

---

## Success Criteria Checklist

**Phase 1 Complete When**:
- [ ] EntryAssemblyEngine implemented + tested
- [ ] OwnershipCandidateEngine implemented + tested
- [ ] RoleDetectionEngine implemented + tested
- [ ] SemanticEntryCandidate model complete
- [ ] F1-score ≥ 0.65 on validation set
- [ ] 0 section detection regressions
- [ ] Code reviewed + merged
- [ ] Documentation complete
- [ ] Ready for Phase 2

---

**Timeline**: 3 weeks (end of Week 3)  
**Next Phase**: Stabilization + LocalPropagationEngine
