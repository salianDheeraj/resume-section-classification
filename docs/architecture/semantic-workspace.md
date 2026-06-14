# Semantic Workspace Architecture

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all semantic layer implementations  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the canonical architecture of the semantic workspace—the runtime data structures that represent reconstructed resume structure at every stage from extraction through user correction.

The semantic workspace is NOT monolithic. It comprises distinct layers with explicit ownership boundaries and immutability contracts.

---

## The Five Semantic Layers

```
┌─────────────────────────────────────────────────────────────────┐
│ Layer 5: USER CORRECTION LAYER (Mutable)                        │
│ • SemanticMutation objects (append-only log)                   │
│ • User-directed changes to semantic structure                  │
│ • Immutable records, never modified in-place                   │
└──────────────────┬──────────────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────────────┐
│ Layer 4: DERIVED SEMANTIC STATE (Computed, Ephemeral)           │
│ • ResumeISR reconstructed from (base + mutations)              │
│ • ConfidenceGraph (confidence signals + provenance)            │
│ • AmbiguityGraph (candidate labels + flags)                    │
│ • Recomputed after mutation application                        │
│ • NOT persisted—regenerated on demand                          │
└──────────────────┬──────────────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────────────┐
│ Layer 3: BASE ISR (Immutable, Frozen)                            │
│ • ResumeISR from completed reconstruction pipeline             │
│ • SemanticEntry objects with span lineage                      │
│ • SemanticSection objects with entry groupings                 │
│ • Frozen after pipeline (ConfigDict frozen=True)               │
│ • Never modified, only referenced                              │
└──────────────────┬──────────────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────────────┐
│ Layer 2: SEMANTIC RECONSTRUCTION (Immutable Artifacts)          │
│ • CandidateEntryGroup from ContinuationReconstructor           │
│ • Intermediate semantic state (sections, roles, confidence)    │
│ • Artifacts saved to disk (not modified)                       │
│ • Used for debugging/replay only                               │
└──────────────────┬──────────────────────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────────────────────┐
│ Layer 1: IMMUTABLE EVIDENCE LAYER                               │
│ • EvidenceSpan objects (frozen, write-once)                    │
│ • PDF geometry & typography (bbox, font_size, reading_order)   │
│ • Extraction metadata (source, confidence, provenance)         │
│ • Never modified after extraction                              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Layer 1: Immutable Evidence Layer

### Data Model

```python
class EvidenceSpan(BaseModel):
    """Immutable evidence from PDF extraction"""
    model_config = ConfigDict(frozen=True)
    
    # Core identification
    id: UUID                                    # Unique span ID
    page: int                                   # Page number (0-indexed)
    
    # Geometry (evidence of visual layout)
    bbox: BoundingBox                           # (x0, y0, x1, y1)
    reading_order_index: int                    # Sequential extraction order
    
    # Extracted content
    text: str                                   # Raw extracted text
    
    # Metadata (evidence of typography)
    extraction_source: str = "pymupdf"
    extraction_confidence: float = 1.0          # Extraction fidelity
    provenance: dict = Field(default_factory=dict)  # Font size, color, etc.

class EvidenceDocument(BaseModel):
    """Container for all evidence spans"""
    model_config = ConfigDict(frozen=True)
    
    document_id: str
    spans: list[EvidenceSpan]
    metadata: dict = Field(default_factory=dict)
```

### Ownership Boundaries

- **Owner**: Extraction pipeline only
- **Creator**: PyMuPDF extraction → creates EvidenceSpan objects
- **Mutability**: Immutable (frozen=True)
- **Lifetime**: From extraction → end of system lifetime
- **Queries**: Semantic layer may READ, never MODIFY

### Authority

Evidence is the lowest level of authority. No semantic layer may question or rewrite evidence. Semantic layers build on evidence but never override it.

**Allowed Operations:**
- Read span properties
- Query span by ID
- Filter spans by page/region
- Retrieve span provenance

**Forbidden Operations:**
- Modify any span property
- Reorder spans
- Delete spans
- Change provenance

### Relationship to Higher Layers

Every higher layer maintains a reference chain back to evidence:
```
EvidenceSpan
    ↑ referenced by
CandidateEntryGroup.span_ids
    ↑ referenced by
SemanticEntry.span_ids
    ↑ referenced by
SemanticSection.entry_ids
```

Evidence immutability cascades: if evidence cannot change, all higher structures must remain consistent with evidence.

---

## Layer 2: Semantic Reconstruction Artifacts

### Data Models

```python
class CandidateEntryGroup(BaseModel):
    """Temporary grouping created by ContinuationReconstructor"""
    model_config = ConfigDict(extra="ignore")
    
    group_id: UUID
    anchor_span_id: UUID                        # Starting span
    span_ids: list[UUID]                        # Grouped spans
    page_index: int
    running_confidence: float                   # EMA momentum
    trace: dict                                 # Reconstruction metadata

class RoleMarker(BaseModel):
    """Detected semantic role in span"""
    role_type: str                              # ROLE_TITLE, DATE_RANGE, etc.
    text: str
    confidence: float                           # 0.0-1.0
    span_id: UUID                               # Back-reference to evidence

class ReconstructionArtifact(BaseModel):
    """Intermediate semantic state saved for debugging"""
    model_config = ConfigDict(frozen=True)
    
    stage_name: str                             # Pipeline stage name
    timestamp: datetime
    candidate_groups: list[CandidateEntryGroup]
    detected_roles: dict[UUID, list[RoleMarker]]
    section_boundaries: list[int]               # Span indices
    penalty_trace: dict                         # Containment penalties
```

### Ownership Boundaries

- **Owner**: Semantic reconstruction pipeline
- **Creator**: Each pipeline stage produces artifacts
- **Mutability**: Immutable after pipeline (frozen=True recommended)
- **Lifetime**: From pipeline completion → end of system lifetime
- **Queries**: Debugging, replay, and audit systems may READ

### Artifact Storage

Artifacts are persisted to disk for replay and debugging:

```
artifact_store/{document_id}/
    ├── stage_01_extraction.json          # RawDocument
    ├── stage_02_fragmentation.json       # FragmentedDocument
    ├── stage_03_normalization.json       # NormalizedDocument
    ├── stage_04_local_grouping.json      # GroupedDocument
    ├── stage_05_heading_detection.json   # DocumentWithHeadings
    ├── stage_06_section_assembly.json    # DocumentWithSections
    ├── stage_07_layout_topology.json     # DocumentWithTopology
    ├── stage_08_reading_order.json       # DocumentWithOrder
    ├── stage_09_entry_assembly.json      # AssembledDocument
    └── stage_10_ownership.json           # ReconstructedDocument
```

### Authority

Reconstruction artifacts are read-only records of pipeline execution. They document HOW semantic structure was created. They may not be modified, only queried.

**Allowed Operations:**
- Query reconstruction trace
- Retrieve intermediate semantic states
- Replay from saved artifact
- Compare before/after artifact versions

**Forbidden Operations:**
- Modify artifact in-place
- Change pipeline stage output
- Delete reconstruction history
- Overwrite with corrected state

---

## Layer 3: Base ISR (Immutable, Frozen)

### Data Model

```python
class SemanticEntry(BaseModel):
    """Semantic entry (job, degree, project)"""
    model_config = ConfigDict(extra="ignore")
    
    # Identity
    id: UUID                                    # Stable content-derived ID
    entry_type: str                             # "experience", "education", "project"
    
    # Content
    title: str | None                           # Job title / Degree name
    organization: str | None                    # Company / University
    date_range: str | None                      # "Jan 2020 - Dec 2022"
    location: str | None                        # "San Francisco, CA"
    
    # Evidence lineage (immutable reference chain)
    fragment_ids: list[UUID]                    # Constituent fragments
    span_ids: list[UUID]                        # Back-references to evidence
    
    # Confidence
    running_confidence: float                   # 0.0-1.0
    coherence: float                            # (has title + org + date) / 3
    
    # Semantic candidates (multi-label)
    section_candidates: list[dict]              # {"label": str, "confidence": float}
    
    # Ambiguity tracking
    ambiguity_flags: list[str]                  # Detected ambiguities
    
    # Metadata
    trace: dict                                 # How entry was created
    provenance: dict                            # Signal sources


class SemanticSection(BaseModel):
    """Collection of related entries"""
    model_config = ConfigDict(extra="ignore")
    
    # Identity
    id: UUID
    label: str                                  # "Experience", "Education", "Projects"
    confidence: float                           # 0.0-1.0
    
    # Entry grouping
    entry_ids: list[UUID]                       # Entries in section
    
    # Semantic candidates
    candidate_labels: list[dict]                # Alternative labels


class ResumeISR(BaseModel):
    """Parsed Resume Structure Output"""
    model_config = ConfigDict(extra="ignore", frozen=True)  # FROZEN
    
    # Identification
    document_id: str
    original_filename: str
    
    # Core output
    entries: list[SemanticEntry]                # All entries
    sections: list[SemanticSection]             # All sections
    
    # Evidence layer
    evidence_spans: list[EvidenceSpan]          # All extracted spans
    
    # Metadata
    extraction_metadata: dict
    parse_trace: ParseTrace
    failure_classification: str | None
    
    # Parser output timestamp
    created_at: datetime
```

### Ownership Boundaries

- **Owner**: Reconstruction pipeline
- **Creator**: Final pipeline stage (Stage 10: Ownership)
- **Mutability**: Frozen (ConfigDict frozen=True) — write-once
- **Lifetime**: Created at pipeline completion, never modified
- **Queries**: UI, corrections, auditing may READ, never MODIFY

### Authority

The base ISR is the canonical parser proposal. It represents what the parser determined should be the resume structure.

The base ISR is the source of truth for semantic reconstruction. All corrections are applied OVER this base, never to this base.

**Allowed Operations:**
- Read entry/section properties
- Query by entry ID or section ID
- Retrieve span lineage
- Inspect parser confidence

**Forbidden Operations:**
- Modify entry or section in-place
- Change entry_type after creation
- Reassign span_ids
- Update confidence scores
- Delete entries or sections

### Persistence

Base ISR is persisted in artifact store:

```
artifact_store/{document_id}/
    └── base_isr.json (frozen, write-once)
```

### Immutability Contract

```python
# Pydantic enforces immutability at runtime
base_isr = ResumeISR(...)
base_isr.entries[0].entry_type = "education"   # TypeError: frozen model
```

---

## Layer 4: Derived Semantic State (Ephemeral)

### Data Models

```python
class ConfidenceSignal(BaseModel):
    """Named signal contributing to confidence"""
    name: str                                   # e.g., "typography_alignment"
    value: float                                # 0.0-1.0
    source: str                                 # How signal was measured
    confidence: float                           # Signal reliability
    explanation: str                            # Plain text rationale

class ConfidenceEdge(BaseModel):
    """Confidence value with signal provenance"""
    value: float                                # 0.0-1.0
    signals: list[ConfidenceSignal]             # Component signals
    formula: str                                # How signals combined
    threshold: float | None                     # Threshold for decision
    meets_threshold: bool                       # Passed threshold?
    reasoning: str                              # Explanation

class AmbiguityFlag(BaseModel):
    """Detected semantic ambiguity"""
    flag_type: str                              # e.g., "academic_role_overlap"
    severity: str                               # "low", "medium", "high"
    description: str                            # Human-readable explanation
    candidates: list[str]                       # Valid interpretations

class CorrectedSemanticEntry(BaseModel):
    """Entry after applying mutations"""
    # All fields from SemanticEntry
    ... (same as SemanticEntry)
    
    # Additional: correction metadata
    applied_correction_id: UUID | None          # If corrected
    applied_correction_type: str | None         # Mutation type
    original_from_base: SemanticEntry           # Parser proposal
    confidence_graph: ConfidenceEdge            # Explained confidence
    ambiguity_flags: list[AmbiguityFlag]        # All ambiguities

class DerivedSemanticState(BaseModel):
    """Computed semantic state from (base_isr + mutations)"""
    # NOT frozen — recomputed after mutations
    
    base_isr_id: str
    applied_mutations: list[UUID]               # Mutations in order
    timestamp: datetime                         # Reconstruction time
    
    # Corrected structure
    entries: list[CorrectedSemanticEntry]
    sections: list[SemanticSection]             # May be reordered
    
    # Graphs
    confidence_graph: dict[UUID, ConfidenceEdge]    # Per entry
    ambiguity_graph: dict[UUID, list[AmbiguityFlag]]  # Per entry
```

### Ownership Boundaries

- **Owner**: Semantic layer (UI, corrections)
- **Creator**: `reconstruct_from_base_and_mutations()` function
- **Mutability**: Ephemeral (recomputed after each mutation)
- **Lifetime**: Lives only during UI session, not persisted
- **Queries**: UI displays, correction handlers read

### Authority

Derived state is a VIEW of the corrected semantic structure. It is NOT authoritative. The base ISR + mutations are authoritative.

At any time, derived state can be thrown away and recomputed from (base_isr + mutations).

**Allowed Operations:**
- Read corrected entry/section properties
- Display to user
- Query by entry ID
- Reconstruct after mutation

**Forbidden Operations:**
- Modify in-place (triggers reconstruction instead)
- Persist to disk (reconstruct on demand)
- Create correction based on derived state (use base_isr + mutations)

### Recomputation Function

```python
def reconstruct_semantic_state(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> DerivedSemanticState:
    """
    Deterministically compute current state from immutable components.
    
    Args:
        base_isr: Parser output (immutable base)
        mutations: User corrections (append-only log)
    
    Returns:
        Current semantic state (ephemeral, recomputed)
    
    Properties:
        - Deterministic (identical inputs → identical output)
        - Replayable (can compute historical states)
        - Explainable (mutations drive all changes)
    """
    current_entries = deepcopy(base_isr.entries)
    
    for mutation in sorted(mutations, key=lambda m: m.sequence_index):
        current_entries = apply_mutation(current_entries, mutation)
    
    return DerivedSemanticState(
        base_isr_id=base_isr.document_id,
        applied_mutations=[m.id for m in mutations],
        entries=current_entries,
        confidence_graph=compute_confidence_graph(current_entries),
        ambiguity_graph=compute_ambiguity_graph(current_entries)
    )
```

### Caching Considerations

Derived state MAY be cached for performance (UI responsiveness), but:

1. Cache must be invalidated after EACH mutation
2. Cache key must include (base_isr_id, mutation_sequence)
3. Cache must be regenerated on demand
4. Never serialize cache to disk

```python
# Cache with proper invalidation
_semantic_state_cache = {}

def get_current_semantic_state(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> DerivedSemanticState:
    cache_key = (base_isr.id, len(mutations))
    
    if cache_key not in _semantic_state_cache:
        _semantic_state_cache[cache_key] = \
            reconstruct_semantic_state(base_isr, mutations)
    
    return _semantic_state_cache[cache_key]

def invalidate_cache():
    """Invalidate cache after mutation"""
    _semantic_state_cache.clear()
```

---

## Layer 5: User Correction Layer (Append-Only)

### Data Model

```python
class SemanticMutation(BaseModel):
    """Immutable record of user correction"""
    model_config = ConfigDict(frozen=True)
    
    # Identity
    id: UUID                                    # Unique mutation ID
    base_isr_id: str                            # Which ISR mutated
    mutation_sequence_index: int                # Order in mutation log
    
    # Mutation specifics
    type: str                                   # Mutation type
    timestamp: datetime
    user_id: str
    
    # Type-specific payload (discriminated union)
    target_entry_id: UUID | None
    target_section_id: UUID | None
    old_value: Any                              # Original state
    new_value: Any                              # Corrected state
    
    # Ancestry
    parent_mutation_id: UUID | None             # Chain of corrections
    ancestry: list[UUID] = Field(default_factory=list)
    
    # Metadata
    affected_region: list[UUID]                 # Entries/spans affected
    rationale: str | None                       # Why user made this change
    confidence_before: float | None             # Parser confidence before
    confidence_after: float | None              # User's perceived confidence

class MutationLog(BaseModel):
    """Append-only log of mutations"""
    model_config = ConfigDict(frozen=True)
    
    base_isr_id: str
    mutations: list[SemanticMutation] = Field(default_factory=list)
    
    # Metadata
    created_at: datetime
    last_mutation_at: datetime | None
```

### Ownership Boundaries

- **Owner**: User (via UI corrections)
- **Creator**: Correction handlers (UI)
- **Mutability**: Immutable (frozen=True), append-only
- **Lifetime**: Created on correction, never modified
- **Queries**: Replay, audit, undo/redo

### Authority

Mutations are the authoritative record of user-driven changes. They are immutable and append-only.

The final semantic state is computed from (base_isr + mutations). No other representation of "corrected state" exists.

**Allowed Operations:**
- Append new mutation to log
- Query mutations by base_isr_id
- Replay mutations to reconstruct historical state
- Query ancestry chain

**Forbidden Operations:**
- Modify mutation in-place
- Delete mutation
- Reorder mutations
- Merge/compact mutations

### Persistence

Mutations are persisted in append-only log:

```
artifact_store/{document_id}/
    └── mutations.jsonl (append-only, line-delimited JSON)
```

Each line is a single mutation. File is never truncated or modified, only appended.

### Mutation Types

```python
# Supported mutation types
MUTATION_TYPES = {
    "relabel_entry":        # Change entry_type
    "relabel_section":      # Change section label
    "split_entry":          # Divide entry into two
    "merge_entries":        # Combine two entries
    "move_entry":           # Move entry to different section
    "resolve_ambiguity":    # User chooses among candidates
    "restore_parser_proposal": # Revert to original parser proposal
}
```

---

## Workspace Synchronization Contract

### Frontend ↔ Backend State Sync

```
┌────────────────────────────┐
│ Frontend (React)           │
│ • Displays derived state   │
│ • Applies user corrections │
│ • Sends mutations to API   │
└──────────────┬─────────────┘
               │ POST /api/corrections
               │ (SemanticMutation object)
               ▼
┌────────────────────────────┐
│ Backend API                │
│ • Validates mutation       │
│ • Appends to mutation log  │
│ • Reconstructs state       │
└──────────────┬─────────────┘
               │ Returns new DerivedSemanticState
               ▼
┌────────────────────────────┐
│ Frontend (React)           │
│ • Updates display          │
│ • Shows corrected structure│
└────────────────────────────┘
```

### State Consistency Rules

1. **Single Source of Truth**: Base ISR + Mutations
   - Not derived state
   - Not in-memory objects
   - Not cached UI state

2. **Atomic Mutations**: One mutation = one user action
   - Split creates one mutation (not two)
   - Merge creates one mutation (not two)
   - Relabel creates one mutation (not three)

3. **Deterministic Reconstruction**: Identical mutations → identical state
   - No randomness in reconstruction
   - No environment-dependent behavior
   - Replay produces identical results

4. **Idempotent Operations**: Applying mutation twice is error
   - Mutations recorded in sequence
   - Each mutation applied exactly once
   - No duplicate mutations

---

## Workspace Querying Patterns

### Safe Query Patterns

```python
# ✓ Read base ISR (immutable)
base_entry = base_isr.entries[0]
base_confidence = base_entry.running_confidence

# ✓ Reconstruct derived state (recomputed)
current_state = reconstruct_semantic_state(base_isr, mutations)
current_entry = current_state.entries[0]

# ✓ Query mutation log (append-only)
mutations = load_mutations(document_id)
for m in mutations:
    print(f"User {m.user_id} {m.type} at {m.timestamp}")

# ✓ Trace entry history
entry_history = trace_entry_ancestry(entry_id, base_isr, mutations)
# Returns: [original_entry, corrected_entry_v1, corrected_entry_v2, ...]
```

### Unsafe Query Patterns

```python
# ✗ Modifying base ISR
base_isr.entries[0].entry_type = "research"  # WRONG

# ✗ Modifying derived state in-place
current_state.entries[0].confidence = 0.99   # Changes lost on next reconstruction

# ✗ Using stale cached state
cached_state = get_cached_state()
# Mutations applied, but cache not invalidated
# UI shows outdated state

# ✗ Creating correction from derived state
mutation = SemanticMutation(
    old_value=current_state.entries[0].entry_type,  # WRONG: use base_isr
    new_value="research"
)
```

---

## Workspace Lifecycle

### Initialization

```python
# 1. Extract PDF → Create EvidenceDocument
evidence = extract_pdf(pdf_path)
# evidence.spans: list of frozen EvidenceSpan objects

# 2. Reconstruct → Create base ISR
base_isr = reconstruct_semantic_structure(evidence)
# base_isr: frozen ResumeISR object

# 3. Save artifacts
artifact_store.save_base_isr(document_id, base_isr)
artifact_store.save_mutations(document_id, [])  # Empty initially
```

### Correction Workflow

```python
# 1. UI receives user correction
correction_payload = {
    "type": "relabel_entry",
    "entry_id": "entry_uuid",
    "new_label": "research"
}

# 2. Backend creates mutation
mutation = SemanticMutation(
    base_isr_id=document_id,
    type=correction_payload["type"],
    target_entry_id=correction_payload["entry_id"],
    old_value=base_isr.entries[entry_idx].entry_type,
    new_value=correction_payload["new_label"],
    mutation_sequence_index=next_sequence()
)

# 3. Append to mutation log
mutation_log.append(mutation)
artifact_store.save_mutations(document_id, mutation_log)

# 4. Reconstruct derived state
current_state = reconstruct_semantic_state(base_isr, mutation_log)

# 5. Return corrected state to UI
return {
    "status": "ok",
    "corrected_state": current_state,
    "mutation_id": mutation.id
}
```

### Teardown

```python
# On application close
# Nothing! Base ISR and mutations are immutable
# Derived state is ephemeral and destroyed
# Next session reconstructs from persisted base + mutations
```

---

## File Tree

```
artifact_store/{document_id}/
    ├── base_isr.json               # Parser output (frozen)
    ├── mutations.jsonl             # User corrections (append-only)
    ├── evidence_spans.json         # EvidenceDocument (frozen)
    │
    ├── stage_artifacts/            # Reconstruction stages
    │   ├── 01_extraction.json
    │   ├── 02_fragmentation.json
    │   └── ... (9 more stages)
    │
    ├── overlays/                   # Debug visualizations
    │   ├── raw_spans.png
    │   ├── sections.png
    │   └── ... (14+ overlay types)
    │
    └── traces/
        ├── parse_trace.jsonl       # Pipeline events
        └── mutations_trace.jsonl   # Correction events
```

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF semantic-workspace.md**
