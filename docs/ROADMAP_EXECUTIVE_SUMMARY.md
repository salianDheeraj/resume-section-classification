# IMPLEMENTATION ROADMAP: EXECUTIVE SUMMARY

**Status**: Proposed | **Timeline**: 6-8 weeks (3 phases) | **Scope**: Backend + Frontend refinement

---

## Problem Statement

| Problem | Impact | Solution |
|---------|--------|----------|
| Oversized regions (no entry structure) | Weak semantic grouping | Implement entry detection (heuristic-based) |
| Region inflation (permissive merging) | Merged unrelated content | Refined continuation scoring + penalties |
| Overlay visual clutter | Can't see resume content | 5-layer hierarchy + outline rendering |
| Limited frontend interaction | Hard to debug | Hover/click/focus semantic interaction model |

---

## Core Decisions

### 1. Entry Detection (Backend)
- **Add**: `SemanticEntryCandidate` model + detection pipeline
- **Signals**: Title (typography), dates/org (regex), bullets (indentation), boundaries (gaps)
- **Target**: 75-80% accuracy (acceptable for UI feedback)
- **Why**: Deterministic, explainable, preserves architecture

### 2. Refined Continuation Scoring (Backend)
- **Add**: Penalty modifiers + veto conditions to existing continuity scoring
- **Penalties**: Metadata (-60%), topic shift (-50%), font increase (-40%)
- **Impact**: Region span reduction 20-35%

### 3. 5-Layer Overlay Hierarchy (Frontend)
```
Layer 0: Debug (hidden by default)
Layer 1: Sections (always visible) → Outlines only
Layer 2: Entries (hover/click) → Anchor points
Layer 3: Fragments (on demand) → Outlines
Layer 4: Diagnostics (inspect) → Full details
```

### 4. Outline-Based Rendering (Frontend)
- **From**: Large opaque fills (covering resume)
- **To**: Lightweight outlines + anchor points
- **Benefit**: 100% content visible, 40% rendering speedup

### 5. Semantic Interaction (Frontend)
- **States**: Idle → Hover (label) → Click (details) → Focus (double-click)
- **Focus Mode**: Zoom to entry, show related entries only, hide others

### 6. New Diagnostics API (Backend)
- **Endpoint**: `GET /api/debug/semantic/{document_id}` (new)
- **Response**: Sections → Entries + confidence + cohesion + diagnostics

---

## Three-Phase Implementation

### Phase 1: Foundation (Weeks 1-2) 🔨
**Backend Focus**
- [ ] Create `backend/core/entries/` module
- [ ] Implement entry detection (title, dates, bullets, boundaries)
- [ ] Integrate into pipeline (experimental, off by default)
- [ ] Unit tests on 10 resumes

**Frontend**
- [ ] Add entry overlay kind
- [ ] Entry data serialization in API

**Success**: Entry detection F1 ≥ 0.70

---

### Phase 2: Refinement (Weeks 2-3) ⚙️
**Backend**
- [ ] Refined continuation scoring + penalties
- [ ] Semantic cohesion analysis
- [ ] Create `/api/debug/semantic/` endpoint
- [ ] Test on 20 resumes

**Frontend**
- [ ] Layer hierarchy + visibility toggle
- [ ] Outline-only rendering (sections)
- [ ] Anchor rendering (entries)
- [ ] Updated inspector UI

**Success**: 40% faster overlay rendering, no clutter

---

### Phase 3: Polish (Week 3) ✨
**Backend**
- [ ] Enable entry detection by default
- [ ] Ambiguity cluster detection
- [ ] Diagnostic aggregation

**Frontend**
- [ ] Semantic interaction model (hover/click/focus)
- [ ] Inspector refinement (5 tabs)
- [ ] Diagnostics dashboard
- [ ] Keyboard shortcuts

**Success**: Focus mode smooth, diagnostics accurate

---

## Metrics & Success Criteria

| Phase | Metric | Target | Current |
|-------|--------|--------|---------|
| 1 | Entry boundary F1 | ≥ 0.70 | N/A |
| 1 | Region span reduction | -20% | baseline |
| 2 | Overlay rendering speed | 40% faster | baseline |
| 2 | Visual clutter | 90% reduction | high |
| 3 | Diagnostic accuracy | ≥ 85% | N/A |
| 3 | Production incidents | 0 | 0 |

---

## Architecture Constraints (MUST MAINTAIN)

✅ **Deterministic-first**: Reproducible outputs, no randomness  
✅ **Explainable**: Reason codes for all decisions  
✅ **Replayable**: All stages serializable  
✅ **Incremental**: No breaking changes  

❌ **MUST NOT**: Graph systems, ontologies, LLM-native parsing, VLM-first, giant UI rewrites

---

## Key New Data Models

### SemanticEntryCandidate
```python
@dataclass
class SemanticEntryCandidate:
    entry_id: str
    entry_type: str  # "experience", "project", "education"
    title_block_ids: list[str]
    metadata_block_ids: list[str]  # Dates, org, location
    bullet_block_ids: list[str]
    confidence: float
    reason_codes: list[str]
    ambiguity_markers: list[str]
```

### LayerVisibility
```typescript
enum OverlayLayer {
  DEBUG = 0,
  SECTIONS = 1,
  ENTRIES = 2,
  FRAGMENTS = 3,
  DIAGNOSTICS = 4,
}
```

### New API Response
```json
{
  "sections": [
    {
      "entries": [
        {
          "title": "Senior Engineer",
          "metadata": {"org": "Google", "dates": "2020-2023"},
          "bullets": [...],
          "confidence": 0.88,
          "cohesion_score": 0.85
        }
      ]
    }
  ],
  "diagnostics": {...}
}
```

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Entry detection over-segments | Conservative confidence threshold (0.8+), manual validation |
| Frontend rendering slowdown | Profile early, lazy-render, React.memo |
| Ambiguity false positives | Conservative thresholds, extensive tests |
| API breaking changes | New endpoint, backward compatible |

---

## Next Immediate Actions (This Week)

1. ✅ Create `backend/core/entries/` module structure
2. ✅ Implement `SemanticEntryCandidate` dataclass
3. ⬜ Implement title detection (typography signals)
4. ⬜ Write unit tests (5 test cases each)
5. ⬜ Create PR for code review

---

## Key Documents

- **Full Roadmap**: `docs/IMPLEMENTATION_ROADMAP.md` (11 detailed sections)
- **Architecture Decision**: `docs/adr/ADR-004-ENTRY-STRUCTURE-AND-OVERLAY-HIERARCHY.md`
- **Backend Code**: `backend/core/` (extraction, grouping, sections, headings)
- **Frontend Code**: `frontend/components/` (overlay, visualization, inspector)

---

## Timeline Visualization

```
Week 1-2: Entry Detection Foundation     [████░░░░░░]
  ├─ backend/core/entries/
  ├─ Title detection + tests
  └─ Integration into pipeline

Week 2-3: Continuation Refinement         [░░████░░░░]
  ├─ Penalty modifiers + veto conditions
  ├─ Semantic cohesion
  └─ New API endpoint

Week 2-3: Frontend Layer System           [░░████░░░░]
  ├─ Overlay hierarchy
  ├─ Outline rendering
  └─ Layer toggles

Week 3: Interaction + Diagnostics        [░░░░████░░]
  ├─ Hover/click/focus
  ├─ Inspector refinement
  └─ Diagnostics dashboard

Weeks 4-8: Testing, Validation, Polish   [░░░░░░████]
  ├─ 50-resume validation
  ├─ Performance testing
  └─ Production readiness
```

---

## Principle

> The system does NOT need perfect semantic reconstruction.  
> It needs **stable, usable, debuggable semantic interaction**.

Entry detection via heuristics is sufficient. Overlay layering is proven UX. Confidence enables informed decisions.

---

**Status**: Ready for architecture review and Phase 1 kickoff  
**Next Review**: After Phase 1 completion (Week 2)
