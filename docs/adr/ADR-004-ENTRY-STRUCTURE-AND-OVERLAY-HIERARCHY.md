# ADR-004: Entry-Level Semantic Structure & Overlay Hierarchy Refinement

**Status**: Proposed (Phase 1 decision point)  
**Date**: 2026-05-20  
**Deciders**: Senior Staff Engineer + Architecture Team  
**Scope**: Backend semantic refinement + Frontend visualization (6-8 week roadmap)

---

## Problem Statement

The resume intelligence platform has a complete pipeline (extraction → grouping → semantic tagging) but suffers from two operational problems:

1. **Backend Problem**: System groups content into sections (experience, education, etc.) but cannot decompose sections into entries (individual jobs, projects, degrees). Regions are often oversized blobs merging unrelated content.

2. **Frontend Problem**: Overlay visualization is cluttered. Giant colored boxes cover resume content. No semantic hierarchy. Interaction limited to selection. Difficult to debug.

---

## Context

### Current Architecture (Correct)
```
Deterministic evidence extraction
  ↓
Probabilistic semantic grouping (regions, blocks)
  ↓
Confidence-aware semantic interpretation
  ↓
Locality-bounded semantic reconstruction
```

This architecture must remain. No graph systems, ontologies, or LLM-native parsing.

### Current Capabilities
- ✓ Span-level extraction + block assembly
- ✓ Adaptive region clustering
- ✓ HeadingCandidateEngine (fuzzy matching)
- ✓ SectionCandidate resolution
- ✓ Confidence scoring
- ✗ **Entry structure** (missing)
- ✗ **Frontend layering** (missing)

### Why Now?
- System is stable enough for refinement
- Entry-level structure is the next bottleneck
- Frontend is a usability blocker

---

## Decisions

### Decision 1: Implement Entry-Level Semantic Structure in Backend

**Option A**: Implement full entry detection with ML-based boundary scoring  
**Option B**: Implement entry detection with heuristic signals only (chosen)  
**Option C**: Do nothing, accept oversized regions

**Rationale for B**:
- Preserves deterministic-first principle
- Heuristic signals (title detection, date patterns, bullet grouping, indentation) are explainable
- Can be validated without training data
- Failures are debuggable

**Entry Detection Signals**:
1. Title detection (typography + lexical)
2. Metadata extraction (dates, org, location)
3. Bullet grouping (indentation + continuity)
4. Boundary scoring (gap analysis + cohesion)

**New Data Model**:
```python
@dataclass
class SemanticEntryCandidate:
    entry_id: str
    entry_type: str  # "experience", "project", "education", "achievement"
    title_block_ids: list[str]
    metadata_block_ids: list[str]
    bullet_block_ids: list[str]
    confidence: float
    reason_codes: list[str]
    ambiguity_markers: list[str]
```

**Trade-offs**:
- ✓ Explainable, deterministic, testable
- ✗ Won't achieve 100% accuracy (targeting 75-80%)
- ✗ Requires manual validation on diverse resumes

**Recommendation**: ACCEPT. System doesn't need perfect reconstruction. Needs stable, usable, debuggable entries.

---

### Decision 2: Refine Continuation Scoring with Context-Aware Penalties

**Option A**: Keep current continuity scoring (permissive)  
**Option B**: Add penalty modifiers and veto conditions (chosen)  
**Option C**: Rewrite entire grouping algorithm

**Rationale for B**:
- Current score too permissive → merges unrelated content
- Adding penalties preserves existing logic while fixing edge cases
- Minimal risk of regression
- Easy to tune thresholds

**Penalty Modifiers**:
1. Metadata transition detected → multiply by 0.4
2. Topic shift detected → multiply by 0.5
3. Font size increase → multiply by 0.6

**Veto Conditions** (force break):
1. Next block is a section heading
2. Column boundary detected

**Trade-offs**:
- ✓ Surgical fix, low risk
- ✓ Easily adjustable thresholds
- ✗ May still have edge cases

**Recommendation**: ACCEPT. Incremental refinement of existing system.

---

### Decision 3: Implement 5-Layer Overlay Hierarchy in Frontend

**Option A**: Keep all overlays rendered simultaneously  
**Option B**: Implement 5-layer hierarchy with visibility toggle (chosen)  
**Option C**: Redesign entire overlay system

**Layer Structure**:
```
Layer 0 (Debug): raw, reading-order (hidden by default)
Layer 1 (Sections): section overlays (always visible)
Layer 2 (Entries): entry-level groups (show on hover/click)
Layer 3 (Fragments): fragment-level (show on demand)
Layer 4 (Diagnostics): ambiguity, confidence (show on inspect)
```

**Rendering Strategy**:
- Layer 1 (Sections): Outline-only + thin strokes
- Layer 2 (Entries): Anchor points + labels
- Other layers: Fine-grained on demand

**Trade-offs**:
- ✓ Dramatically reduces visual clutter
- ✓ Enables hierarchical interaction
- ✓ Backward compatible (layers toggleable)
- ✗ Requires frontend refactoring

**Recommendation**: ACCEPT. Core usability improvement.

---

### Decision 4: Switch from Fill-Based to Outline-Based Overlay Rendering

**Option A**: Keep large opaque fills  
**Option B**: Use outlines + anchor points (chosen)  
**Option C**: Use text highlighting only

**Rendering Modes**:
- **Sections**: Light outlines (stroke: 1-2px, opacity: 0.5)
- **Entries**: Anchor circles + dashed outline on select
- **Debug**: Full fills (existing)

**Why Outlines**:
- ✓ 100% resume content visible (no coverage)
- ✓ 40%+ faster rendering
- ✓ Better visual hierarchy
- ✗ Less "visible" without interaction

**Recommendation**: ACCEPT. Outlines are standard in professional tools (Google Docs, Figma).

---

### Decision 5: Add Semantic Cohesion Scoring Within Sections

**Option A**: Use existing confidence scores only  
**Option B**: Add semantic cohesion analysis (chosen)  
**Option C**: Skip cohesion metrics

**Cohesion Dimensions**:
1. Lexical continuity (word overlap)
2. Temporal continuity (date patterns)
3. Typography stability (font properties)
4. Structural integrity (bullet groups)
5. Metadata placement

**Use Cases**:
- Detect fragmented entries (low cohesion → split entries)
- Ambiguity detection
- Entry boundary confidence

**Trade-offs**:
- ✓ Enables fine-grained diagnostics
- ✓ Detects real problems (fragmentation)
- ✗ Adds complexity to scoring

**Recommendation**: ACCEPT. Essential for quality metrics.

---

### Decision 6: Create New Semantic Visualization API Endpoint

**Option A**: Keep existing `/api/debug/geometry/{document_id}`  
**Option B**: Add new `/api/debug/semantic/{document_id}` (chosen)  
**Option C**: Modify existing endpoint

**New Response Structure**:
```json
{
  "document_id": "...",
  "sections": [
    {
      "section_id": "...",
      "entries": [
        {
          "entry_id": "...",
          "entry_type": "experience",
          "title": "Senior Engineer",
          "metadata": {...},
          "bullets": [...],
          "confidence": 0.88,
          "boundary_confidence": {start: 0.95, end: 0.82},
          "cohesion_score": 0.85
        }
      ]
    }
  ],
  "diagnostics": {...}
}
```

**Trade-offs**:
- ✓ Backward compatible (new endpoint)
- ✓ Clear separation of concerns
- ✗ Slight API duplication

**Recommendation**: ACCEPT. Cleaner than modifying existing endpoint.

---

### Decision 7: Implement Semantic Interaction Model (Hover/Click/Focus)

**Option A**: Selection only (current)  
**Option B**: Hover + Click + Focus mode (chosen)  
**Option C**: No interaction changes

**Interaction States**:
- **Idle**: No overlay selected
- **Hover**: Show label, highlight outline
- **Selected**: Show full details in sidebar, expand bounds
- **Focused**: Double-click → zoom to entry, show related entries only

**Trade-offs**:
- ✓ Progressive disclosure (cleaner UX)
- ✓ Reduces information overload
- ✗ Requires UX design + testing

**Recommendation**: ACCEPT. Modern interaction pattern. Tested in many platforms.

---

### Decision 8: Three-Phase Implementation (6-8 Weeks)

**Phase 1** (Weeks 1-2): Entry detection + continuation refinement  
**Phase 2** (Weeks 2-3): Overlay hierarchy + frontend layers  
**Phase 3** (Week 3): Interaction model + diagnostics dashboard

**Rationale**:
- ✓ Parallel backend/frontend work
- ✓ Incremental risk reduction
- ✓ Clear merge points for review
- ✗ Requires coordination

**Recommendation**: ACCEPT. Proven phased approach.

---

## Consequences

### Short-term (Weeks 1-3)
- ✓ Entries detected and scored in backend
- ✓ Frontend overlay clutter dramatically reduced
- ✓ Interaction model enables debugging
- ✗ Entry detection not 100% accurate (expected)
- ✗ Some UI/UX Polish work remains

### Medium-term (Weeks 4-8)
- ✓ Entry structure stable and production-ready
- ✓ Operator confidence in output improves
- ✓ Debugging ergonomics significantly better
- ✗ Some edge cases remain (acceptable)

### Long-term (Future)
- ✓ Foundation for advanced features (entry deduplication, comparison, export)
- ✓ Better semantic understanding enables better section classification
- ✗ Multi-document analysis still requires additional work

---

## Metrics & Validation

### Success Criteria

**Phase 1**:
- Entry boundary F1-score ≥ 0.70 (20-resume validation set)
- Region span reduction ≥ 20% vs. baseline
- No regressions in existing section detection

**Phase 2**:
- Frontend overlay rendering 40%+ faster
- Layer toggle functionality 100% working
- Inspector shows entry structure correctly

**Phase 3**:
- Diagnostic accuracy ≥ 85%
- Focus mode UX validated by user testing
- 0 production incidents related to entry detection

### Validation Plan
- Manual annotation of 20 resumes (entry boundaries)
- 50-resume test suite (diverse formats)
- Performance testing (large documents 30+ pages)
- User testing (3-5 operators)

---

## Constraints & Limitations

### Must Maintain
✓ Deterministic-first architecture (no randomness)  
✓ Explainability (reason codes for all decisions)  
✓ Replayability (all stages serializable)  
✓ Incremental evolution (no breaking changes)

### Must NOT Introduce
✗ Graph systems  
✗ Ontology/RDF systems  
✗ LLM-native parsing  
✗ VLM-first architecture  
✗ Giant frontend rewrites  

---

## Rationale Summary

This decision set addresses two critical production problems (region inflation + frontend clutter) while preserving the deterministic-first architecture that makes the system reliable and debuggable.

**Core Principle**: The system does NOT need perfect semantic reconstruction. It needs **stable, usable, debuggable semantic interaction**.

Entry detection via heuristic signals is sufficient for this goal. Overlay layering is a proven interaction pattern. Confidence scoring enables operators to make informed decisions.

---

## Related Decisions
- ADR-001: Deterministic evidence extraction (foundation)
- ADR-002: Locality-bounded semantic reconstruction (existing)
- ADR-003: Confidence-aware tagging (existing)

---

## Open Questions

1. **Entry Type Detection**: Should we classify entries (experience vs. project vs. education) or leave this to user correction?
   - Current proposal: Auto-detect for common patterns, allow user override
   
2. **Ambiguity Thresholds**: How aggressive should ambiguity detection be?
   - Current proposal: Conservative (prefer no alert vs. false alert)
   
3. **Performance**: Will large documents (50+ pages) render smoothly?
   - Mitigation: Lazy-render entries, profile early

4. **User Adoption**: Will operators trust entry-level suggestions?
   - Mitigation: Make confidence scores visible, enable/disable per operator preference

---

## References

- [Implementation Roadmap](./IMPLEMENTATION_ROADMAP.md)
- [Current Backend Architecture](../backend/README.md)
- [Frontend Visualization System](../app/debug/page.tsx)

---

## Sign-Off

- **Author**: Senior Staff Engineer
- **Date**: 2026-05-20
- **Status**: Ready for Architecture Review
- **Next Step**: Implementation Phase 1 kickoff
