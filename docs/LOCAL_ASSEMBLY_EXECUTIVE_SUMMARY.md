# LOCAL STRUCTURAL ASSEMBLY PHASE: Executive Summary

**Status**: Phase 2 Implementation | **Timeline**: 8-12 weeks (3 phases) | **Scope**: Entry reconstruction + hierarchical semantic understanding

---

## The Transition

### Current State (Section Blobs)
```
Resume
  ├── Section (Experience)
  │     └── [Huge merged content]
  └── Section (Education)
        └── [Another huge blob]
```

### Target State (Entry Hierarchy)
```
Resume
  ├── Section (Experience)
  │     ├── Entry (Senior Engineer @ Google 2020-2023)
  │     │     ├── ORGANIZATION: Google
  │     │     ├── ROLE_TITLE: Senior Software Engineer
  │     │     ├── DATE_RANGE: 2020-2023
  │     │     └── BULLETS: [Led team..., Improved...]
  │     └── Entry (Engineer @ Microsoft 2018-2020)
  │           ├── ORGANIZATION: Microsoft
  │           ├── ROLE_TITLE: Software Engineer
  │           └── ...
  └── Section (Education)
        └── Entry (B.S. CS @ CMU 2018)
              ├── ORGANIZATION: Carnegie Mellon University
              ├── DEGREE_TYPE: B.S.
              └── ...
```

---

## Core Problem

| Problem | Impact | Solution |
|---------|--------|----------|
| No entry structure | Can't distinguish individual jobs | EntryAssemblyEngine (boundary detection) |
| Region inflation | Merged unrelated content | ContinuationStabilizer (veto + decay) |
| Weak ownership | Blocks don't know which entry | OwnershipCandidateEngine + propagation |
| No role extraction | Can't find org/title/dates | RoleDetectionEngine (pattern + local) |
| Frontend can't interact | No entry-level UI | Entry overlay + focus mode |

---

## Four Core Engines

### 1. EntryAssemblyEngine
**Detects entry boundaries** within sections
- Title detection (typography + lexical)
- Spacing gap analysis
- Metadata pattern matching
- Boundary confidence scoring

**Output**: `EntryBoundaryCandidate` list

### 2. OwnershipCandidateEngine
**Maps blocks → entries**
- Position proximity scoring
- Semantic continuity
- Typography alignment
- Indentation consistency

**Output**: `OwnershipCandidate` per block

### 3. RoleDetectionEngine
**Identifies semantic roles**
- ORGANIZATION (company, school)
- ROLE_TITLE (job title, degree)
- DATE_RANGE (employment, graduation)
- LOCATION (office, city)
- BULLET (achievements)

**Output**: `RoleCandidate` list

### 4. ContinuationResolver
**Stabilizes block grouping**
- Veto rules (section headings, page breaks)
- Penalty modifiers (metadata, topic shift, font change)
- Propagation decay (confidence × 0.85^distance)
- Boundary detection

**Output**: `ContinuationAnalysis`

---

## Data Model

### SemanticEntryCandidate
```python
@dataclass
class SemanticEntryCandidate:
    entry_id: str
    entry_type: str  # EXPERIENCE, EDUCATION, PROJECT
    
    # Roles detected
    organization_candidates: list[RoleCandidate]
    role_title_candidates: list[RoleCandidate]
    date_range_candidates: list[RoleCandidate]
    bullet_candidates: list[RoleCandidate]
    
    # Confidence
    overall_confidence: float  # 0-1
    boundary_confidence: float
    internal_coherence_score: float
    
    # Ambiguity
    ambiguity_markers: list[str]
    reason_codes: list[str]
```

---

## Bounded Local Reasoning

**NOT global optimization.** Instead:

1. **Identify anchors** (high-confidence titles, dates, org)
2. **Propagate locally** (within 200 points, max 3 iterations)
3. **Decay confidence** (0.85× per iteration)
4. **Stop safely** (convergence threshold or ambiguity limit)
5. **Retain ambiguity** (explicit markers, not hidden)

```python
# Pseudo-code
for iteration in range(3):  # Max 3 iterations
    for block in entry.blocks:
        # Find nearby high-confidence anchors
        nearby_anchors = find_nearby(block, distance=200)
        
        # Propagate influence
        influence = sum([anchor.confidence * decay(distance) 
                         for anchor in nearby_anchors])
        
        # Update ownership with 30% influence weight
        block.ownership = 0.7 * old_score + 0.3 * influence
    
    # Check convergence
    if max_change < 0.05:
        break
```

---

## Implementation in 3 Phases

### Phase 1: Foundation (Weeks 1-3)
**Goal**: Basic entry + role detection

**Backend**:
- EntryAssemblyEngine (boundary detection)
- RoleDetectionEngine (patterns)
- OwnershipCandidateEngine
- Data models
- Basic testing (10 resumes)

**Frontend**:
- Entry overlay component
- Debug visualization
- No production UI changes

**Success**: Entry F1 ≥ 0.65, 0 regressions

---

### Phase 2: Stabilization (Weeks 3-6)
**Goal**: Stabilize + refine

**Backend**:
- ContinuationStabilizer (veto rules + penalties)
- LocalPropagationEngine (bounded propagation)
- Debugging artifacts
- Test on 30 resumes

**Frontend**:
- Entry inspector panel
- Ambiguity visualization
- Debug dashboard

**Success**: Region inflation -25%, 85% valid entries

---

### Phase 3: Integration (Weeks 6-8)
**Goal**: Production-ready

**Backend**:
- Enable by default
- Full testing (50+ resumes)
- Performance optimization
- `/api/semantic/entries` endpoint

**Frontend**:
- Focus mode
- Entry search
- Production polish

**Success**: F1 ≥ 0.75, smooth UI, 0 incidents

---

## Key Signals for Entry Detection

### Boundary Detection
- **Start**: Title detection (large font, bold) + spacing gap above
- **End**: Spacing gap below (> 50pt) + next title or metadata

### Title Detection
- Font size increase (> 1.3×)
- Bold flag
- Short text (< 5 words)
- Title case

### Date Patterns
- `\d{4}\s*[-–]\s*\d{4}` (2020 - 2023)
- `\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}` (1/2020 - 3/2023)
- Keywords: "present", "current", "ongoing"

### Org Keywords
- Company: Google, Microsoft, Apple, Amazon, Meta, Netflix, Tesla, Uber
- Educational: Harvard, Yale, Stanford, MIT, Carnegie Mellon, Berkeley

### Bullet Markers
- `^[•\-\*→]\s+` (bullet symbols)
- `^\d+\.\s+` (numbered items)
- Hanging indent pattern

---

## Continuation Stabilization

### Veto Rules (Force Break)
- Section heading detected (font +30%)
- Column boundary (x-position jumps)
- Page boundary (different page_index)
- Large spacing gap (> 50pt)

### Penalty Modifiers
- Metadata transition → × 0.6
- Topic shift (< 15% word overlap) → × 0.5
- Font size increase → × 0.4
- Indentation change → × 0.7

### Decay
- Distance decay: confidence × 0.85^distance

---

## Frontend Entry Interaction

### Entry Overlay
```
┌─────────────────────────────────┐
│ [Senior Engineer @ Google]      │ ← Label
│ ┌─────────────────────────────┐ │
│ │ Senior Software Engineer    │ │ ← Entry outline
│ │ Google, San Francisco, CA   │ │
│ │ January 2020 - December 2023│ │
│ │ • Led team of 5 engineers   │ │ ← Bullets
│ │ • Improved performance by 40%│ │
│ └─────────────────────────────┘ │
└─────────────────────────────────┘
```

### Interaction States
- **Idle**: Thin outline, low opacity
- **Hover**: Label appears, opacity increases
- **Click**: Inspector panel shows
- **Double-click Focus**: Entry zoomed, related entries highlighted

---

## Success Metrics

### Phase 1
- Entry boundary F1-score ≥ 0.65 (20 diverse resumes)
- Basic roles detected
- 0 section detection regressions

### Phase 2
- Region inflation reduced 25%
- Propagation converges (avg 1.5 iterations)
- 85%+ test resumes have valid entries

### Phase 3
- Entry boundary F1 ≥ 0.75
- Focus mode smooth (< 100ms)
- 0 production incidents
- Operator confidence ≥ 4/5

---

## Architecture Principles (Preserved)

✅ **Deterministic**: Reproducible from geometry only  
✅ **Explainable**: Reason codes for all decisions  
✅ **Replayable**: All stages serializable  
✅ **Bounded**: Local reasoning, no global optimization  
✅ **Frontend-compatible**: JSON REST API  
✅ **Incrementally evolvable**: Can disable, no breaking changes  

❌ **NO**: Graph systems, ontologies, LLM-native, VLM-first

---

## API Evolution

### New Endpoint: `/api/semantic/entries`

```json
{
  "sections": [
    {
      "section_id": "sec_1",
      "section_type": "experience",
      "entries": [
        {
          "entry_id": "entry_1",
          "entry_type": "EXPERIENCE",
          "confidence": 0.88,
          "organization": "Google",
          "role_title": "Senior Software Engineer",
          "date_range": "2020-2023",
          "location": "San Francisco, CA",
          "bullets": [
            "Led team of 5 engineers",
            "Improved system performance by 40%"
          ],
          "boundary_confidence": 0.92,
          "ambiguity_markers": []
        }
      ]
    }
  ],
  "diagnostics": {
    "total_entries": 23,
    "avg_confidence": 0.81,
    "fragmentation_score": 0.15
  }
}
```

---

## Priority Matrix

| Priority | Task | Impact | Effort | Phase |
|----------|------|--------|--------|-------|
| P0 | EntryBoundaryCandidate | High | Medium | 1 |
| P0 | RoleDetectionEngine | High | Medium | 1 |
| P0 | ContinuationStabilizer | High | Medium | 2 |
| P1 | LocalPropagationEngine | Medium | Medium | 2 |
| P1 | Entry overlay UI | Medium | Medium | 2 |
| P2 | Focus mode | Medium | Low | 3 |
| P2 | Diagnostics dashboard | Low | Medium | 3 |
| P3 | Entry deduplication | Low | High | Future |
| P3 | Cross-entry inference | Low | High | Future |

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Over-segmentation | Start with high confidence (0.8+), manual validation |
| Semantic contamination | Propagation decay, limited iterations, ambiguity markers |
| Performance degradation | Profile early, optimize hot paths, lazy evaluation |
| Breaking changes | New API endpoint, backward compatible |
| False positives in roles | Conservative pattern matching, high threshold |

---

## Next Immediate Actions

1. **This week**: Create `backend/core/entries/` module
2. **This week**: Implement `EntryBoundaryCandidate` dataclass
3. **This week**: Implement `EntryAssemblyEngine` (boundary detection only)
4. **Next week**: Implement `RoleDetectionEngine` (pattern matching)
5. **Next week**: Test on 10 resumes, manual validation
6. **Week 3**: Implement `ContinuationStabilizer`

---

## Key Documents

- **Full Roadmap**: `docs/LOCAL_STRUCTURAL_ASSEMBLY_ROADMAP.md` (12 detailed parts)
- **ADR**: (To be created) Architectural decision record
- **Backend Code**: `backend/core/` (existing architecture)
- **Frontend Code**: `frontend/components/` (entry overlay, inspector)

---

## Timeline

```
Week 1-3:  Entry Detection Foundation              [████░░░░░]
  ├─ EntryAssemblyEngine (boundary detection)
  ├─ RoleDetectionEngine (patterns)
  └─ Basic testing

Week 3-6:  Stabilization + Refinement              [░░░████░░░]
  ├─ ContinuationStabilizer (veto + decay)
  ├─ LocalPropagationEngine (propagation)
  └─ 30-resume validation

Week 6-8:  Production Integration                  [░░░░░████░]
  ├─ Enable by default
  ├─ Focus mode UI
  └─ 50-resume validation

Week 8-12: Polish + Optimization                   [░░░░░░░████]
  ├─ Performance tuning
  ├─ Documentation
  └─ Operator training
```

---

**Status**: Ready for architecture review  
**Next milestone**: Phase 1 kickoff (Week 1)
