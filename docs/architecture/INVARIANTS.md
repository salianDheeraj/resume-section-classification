# Architectural Invariants — Resume Structure Reconstruction Engine

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all implementation  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the **non-negotiable architectural constraints** that define the Resume Structure Reconstruction Engine. These invariants are not suggestions—they are operational requirements that must be enforced by all components, validation systems, and human-assisted correction workflows.

Violation of any invariant represents a critical architectural failure, not an optimization opportunity.

---

## Fundamental Axiom

```
The parser is a PROPOSAL ENGINE.
The UI is a SEMANTIC REFINEMENT SYSTEM.
Human judgment is the ultimate authority over semantic truth.
```

Architectural consequence: No component may bypass this boundary or assume parser output is authoritative.

---

## INVARIANT CATEGORY 1: Evidence Immutability

### I.1.1 — EvidenceSpan Objects Are Write-Once

**Invariant Statement:**  
Once an `EvidenceSpan` object is constructed from PDF extraction, its properties are immutable. No component may modify, reorder, or rewrite EvidenceSpan objects after extraction.

**Rationale:**  
EvidenceSpans are the foundational evidence layer. They represent observed geometric and textual facts from the PDF. Permitting mutation of evidence breaks the entire provenance chain and makes replay impossible.

**Properties Subject to Invariant:**
- `id` (UUID, assigned at extraction)
- `page` (page number)
- `bbox` (bounding box coordinates x0, y0, x1, y1)
- `text` (extracted text content)
- `reading_order_index` (sequential order)
- `extraction_source` (source identifier)
- `extraction_confidence` (extraction certainty)
- `provenance` (metadata dict: font_size, font_name, color, etc.)

**Allowed Behavior:**
```python
# ✓ Create EvidenceSpan once
span = EvidenceSpan(
    id=uuid.uuid4(),
    page=0,
    bbox=BoundingBox(x0=100, y0=200, x1=300, y1=220),
    text="Senior Software Engineer",
    reading_order_index=5,
    provenance={"font_size": 12.5, "font_name": "Arial"}
)

# ✓ Read properties
title = span.text
page_num = span.page

# ✓ Use Pydantic frozen model to enforce immutability
class EvidenceSpan(BaseModel):
    model_config = ConfigDict(frozen=True)  # Enforce immutability
```

**Forbidden Behavior:**
```python
# ✗ Modify span after creation
span.text = "Modified text"  # TypeError: frozen model

# ✗ Reassign bbox coordinates
span.bbox.x0 = 150  # TypeError: frozen model

# ✗ Reorder spans by modifying reading_order_index
span.reading_order_index = 10  # TypeError: frozen model

# ✗ Mutate provenance dict
span.provenance["font_size"] = 14  # TypeError: frozen model
```

**Operational Consequence if Violated:**
- Replay becomes non-deterministic (evidence changes between runs)
- Provenance chain breaks (lineage becomes unreliable)
- Audit trail becomes untrustworthy
- Mutations in semantics cannot be traced to evidence source
- System enters GEOMETRY failure category

**Validation Point:**  
All EvidenceSpan models must use `ConfigDict(frozen=True)` in Pydantic. Runtime code must never attempt to reassign EvidenceSpan properties.

---

### I.1.2 — Geometry Is Evidence, NOT Semantic Truth

**Invariant Statement:**  
Bounding boxes and coordinate spaces represent observed PDF geometry. Geometry is evidence of visual layout. Geometry does NOT determine semantic meaning.

**Rationale:**  
Visual alignment does not imply semantic relationship. A resume may have:
- Text aligned horizontally (same Y) but semantically unrelated
- Text misaligned but logically grouped
- Decorative boxes that contradict logical structure

Treating geometry as semantic truth produces silent corruption.

**Allowed Behavior:**
```python
# ✓ Use geometry for visual grouping PROPOSALS
containment = ContainmentRuntimeContext(spans)
valleys = containment.get_y_valleys(page=0)
# Valleys represent visual gaps, used as SIGNALS

# ✓ Apply geometry as PENALTIES, not RULES
micro_boundary = MicroBoundaryLayer()
decay_factor = micro_boundary.calculate_adaptive_decay(blocks_attached)
# Decay factor WEAKENS confidence, doesn't FORBID continuation

# ✓ Surface geometry in overlays for human inspection
overlay = create_overlay(kind="containment_valley", spans=spans)
# Overlays show geometry for user to VALIDATE semantics
```

**Forbidden Behavior:**
```python
# ✗ Use geometry as hard semantic rule
if span_bbox.y - prev_span_bbox.y > 40:
    # Hard assumption: gap means entry boundary (WRONG)
    force_new_entry()

# ✗ Assume alignment implies relatedness
if span1.bbox.x0 ≈ span2.bbox.x0:
    # Hard assumption: same X position means same topic (WRONG)
    merge_entries()

# ✗ Treat visual crossing as semantic violation
if span_crosses_drawn_line:
    # Hard assumption: line forbids span (WRONG)
    reject_span()
```

**Operational Consequence if Violated:**
- False entry boundaries created by visual artifacts (logos, lines)
- Unrelated spans merged due to accidental alignment
- User corrections ignored when geometry contradicts them
- System enters AMBIGUITY failure category

**Validation Point:**  
Code review: search for conditional logic keyed on geometry properties (bbox.x0, bbox.y, spatial distance) without explicit penalty framing. Any hard rule using geometry is a violation.

---

### I.1.3 — Corrections Never Mutate Extraction Artifacts

**Invariant Statement:**  
User corrections to semantic structure do NOT modify `EvidenceDocument`, `EvidenceSpan` objects, or any extraction-stage artifacts. Corrections exist as a separate mutation layer.

**Rationale:**  
Extraction artifacts are the immutable source of truth. Corrections are overlay mutations. If mutations rewrite extraction, the base state is lost and replay becomes impossible.

**Allowed Behavior:**
```python
# ✓ Corrections exist as SemanticMutation objects
mutation = SemanticMutation(
    type="relabel_entry",
    target_entry_id=entry_id,
    old_label="Experience",
    new_label="Research",
    applied_at=timestamp,
    user_id=user_id
)

# ✓ Store mutations separately
mutation_store.append(mutation)

# ✓ Reconstruct semantic state from base + mutations
final_state = reconstruct_from_base_and_mutations(
    base_isr,
    mutations
)
```

**Forbidden Behavior:**
```python
# ✗ Modify EvidenceSpan after user correction
span.text = "Corrected text"  # Mutates extraction

# ✗ Rewrite ResumeISR in-place
resume_isr.entries[0].entry_type = "education"  # Destructive mutation

# ✗ Delete evidence references
entry.span_ids = []  # Loses provenance

# ✗ Collapse correction into extraction artifact
extracted_document.spans = corrected_spans  # Overwrites source
```

**Operational Consequence if Violated:**
- Original extraction state is lost
- Replay cannot recover base state
- Audit trail shows only final state, not correction history
- Mutations become irreversible
- System cannot answer "what did extraction produce?"

**Validation Point:**  
All correction operations must:
1. Leave EvidenceDocument unchanged
2. Create immutable SemanticMutation objects
3. Store mutations in append-only log
4. Reconstruct final state from (base_isr + mutations)

---

### I.1.4 — Semantic Mutations Cannot Rewrite Provenance

**Invariant Statement:**  
When a user corrects semantic structure (relabel, split, merge), the provenance chain to underlying EvidenceSpans must remain intact. Evidence lineage is immutable.

**Rationale:**  
Provenance answers "why did the system make this decision?" If mutations rewrite provenance, the system can no longer explain its reasoning or validate corrections.

**Allowed Behavior:**
```python
# ✓ Entry after relabel retains span lineage
original_entry = SemanticEntry(
    id=uuid1,
    entry_type="experience",
    span_ids=[span_a_id, span_b_id, span_c_id],
    provenance={
        "source": "continuation_reconstructor",
        "confidence": 0.75,
        "signal_types": ["typography", "spacing", "content"]
    }
)

# User corrects label to "education"
correction = SemanticMutation(
    type="relabel_entry",
    target_entry_id=uuid1,
    old_label="experience",
    new_label="education"
)

# ✓ Corrected entry preserves original provenance
corrected_entry = SemanticEntry(
    id=uuid1,
    entry_type="education",  # Only field changed
    span_ids=[span_a_id, span_b_id, span_c_id],  # UNCHANGED
    provenance={  # UNCHANGED — same as original
        "source": "continuation_reconstructor",
        "confidence": 0.75,
        "signal_types": ["typography", "spacing", "content"]
    },
    applied_correction=correction  # ADDITIONAL field: mutation metadata
)
```

**Forbidden Behavior:**
```python
# ✗ Rewrite provenance source when user corrects
corrected_entry.provenance["source"] = "user_override"  # Lost original reasoning

# ✗ Delete evidence references during split
original_entry.span_ids = [span_a_id]
new_entry.span_ids = [span_b_id, span_c_id]
# But provenance still claims all three — lineage is corrupted

# ✗ Update confidence based on correction
corrected_entry.provenance["confidence"] = 0.95  # Inflates confidence

# ✗ Alter signal_types after merge
merged_entry.provenance["signal_types"] = ["content_only"]  # Rewrites history
```

**Operational Consequence if Violated:**
- Provenance chain becomes unreliable
- System cannot explain why entries were grouped
- Replay produces different confidence values than original
- Audit cannot validate correction necessity
- User cannot debug why system made original decision

**Validation Point:**  
Every mutation must preserve all evidence references. Provenance dicts must never be modified in-place. New entries created by split/merge must maintain references to original provenance.

---

## INVARIANT CATEGORY 2: Deterministic Replayability

### I.2.1 — Identical Inputs Produce Identical Outputs

**Invariant Statement:**  
For any PDF input, running the extraction and reconstruction pipeline produces identical output across multiple runs. Given the same PDF, same configuration, and same environment, the ResumeISR output is byte-for-byte identical (excluding timestamp fields).

**Rationale:**  
Determinism enables:
- Reproducible debugging
- Validation of code changes
- Artifact replay verification
- Test-driven development
- Distributed reproducibility

Non-determinism makes the system untrustworthy and unmaintainable.

**Allowed Behavior:**
```python
# ✓ Same PDF → Same ResumeISR
pdf_input = load_pdf("resume.pdf")
output1 = pipeline.process(pdf_input, config=default_config)
output2 = pipeline.process(pdf_input, config=default_config)

# Properties must be identical (except timestamps)
assert output1.entries == output2.entries
assert output1.sections == output2.sections
assert output1.evidence_spans == output2.evidence_spans
assert output1.failure_classification == output2.failure_classification

# ✓ Timestamps may differ (intentionally excluded from comparison)
# output1.parse_trace.start_time != output2.parse_trace.start_time (OK)
# output1.parse_trace.end_time != output2.parse_trace.end_time (OK)
```

**Forbidden Behavior:**
```python
# ✗ Different output on identical input
output1 = pipeline.process(pdf)
output2 = pipeline.process(pdf)
# assert output1 == output2  # FAILS (nondeterministic)

# ✗ Random ordering of entries
if use_random_shuffle:
    entries.shuffle()  # FORBIDDEN

# ✗ Nondeterministic dictionary iteration
for entry_id in entry_dict:  # Python 3.7+ preserves order, but still risky
    # FORBIDDEN: order depends on dict implementation

# ✗ Set-based ambiguity resolution
candidates = {entry1, entry2, entry3}
selected = list(candidates)[0]  # Set order is nondeterministic

# ✗ Floating-point precision variations
confidence = 1.0 / 3.0 + 1.0 / 3.0 + 1.0 / 3.0
# ≠ 1.0 due to floating-point error (unpredictable across runs)
```

**Operational Consequence if Violated:**
- Artifact replay cannot be validated
- Test suite becomes flaky (failures depend on execution order)
- Debugging is impossible ("it worked yesterday")
- Distributed validation fails
- System enters GEOMETRY or AMBIGUITY failure category

**Validation Point:**  
1. All entry points must use deterministic RNGs with fixed seeds (or no randomness)
2. All collection iteration must use sorted keys
3. All floating-point operations must use stable accumulation (Decimal, Fraction, or bounded integer math)
4. Determinism validation test: run pipeline 10 times on same input, compare outputs

---

### I.2.2 — Replay Must Remain Stable Across Code Changes

**Invariant Statement:**  
When replaying execution from saved artifacts, the output must remain identical to the original run, even after code modifications, library updates, or configuration changes to non-critical parameters.

**Rationale:**  
Replay is used for debugging, testing, and validation. If replay produces different results after code changes, the replay system becomes unreliable. Critical replay properties (determinism, ordering, confidence) must not drift.

**Allowed Changes (Do Not Break Replay Stability):**
- Bug fixes in non-critical path
- Performance optimizations (if logic unchanged)
- Logging/observability improvements
- Comment/documentation updates
- Refactoring (if semantics preserved)

**Forbidden Changes (Break Replay Stability):**
- Changing penalty calculation formulas
- Reordering evidence processing
- Modifying confidence aggregation
- Changing continuation scoring weights
- Altering decay factor calculations

**Allowed Behavior:**
```python
# ✓ Replay produces identical output after refactoring
# Before refactoring:
def calculate_decay_factor_v1(blocks_attached, weak_transitions):
    return max(0.15, 1.0 - (blocks_attached * 0.12 + weak_transitions * 0.06))

# After refactoring (same logic, clearer code):
def calculate_decay_factor_v2(blocks_attached, weak_transitions):
    growth_penalty = blocks_attached * 0.12
    weakness_penalty = weak_transitions * 0.06
    decay = growth_penalty + weakness_penalty
    return max(0.15, 1.0 - decay)

# Replayed artifact produces identical output
assert replay_with_v2(artifact) == original_result_from_v1
```

**Forbidden Behavior:**
```python
# ✗ Changing decay formula breaks replay
# Original:
decay = max(0.15, 1.0 - (blocks_attached * 0.12 + weak_transitions * 0.06))

# Modified (different formula):
decay = max(0.10, 1.0 - (blocks_attached * 0.15 + weak_transitions * 0.08))
# Replayed artifact produces DIFFERENT results (FORBIDDEN)

# ✗ Updating library changes behavior
# Old scipy: sort uses heapsort
# New scipy: sort uses introsort
# Replay produces different ordering (FORBIDDEN)

# ✗ Configuration parameter changes affect replay
config_v1 = {"gap_threshold": 40}
config_v2 = {"gap_threshold": 45}
# Replaying artifact with config_v2 breaks stability (FORBIDDEN)
```

**Operational Consequence if Violated:**
- Replayed artifacts cannot be validated
- Debugging replay becomes unreliable
- System cannot prove code changes don't break correctness
- Regression testing fails
- Historical artifacts become unreliable

**Validation Point:**  
Replay validation must be automated:
```python
def validate_replay_stability():
    for artifact in artifact_store:
        replayed = replay(artifact)
        original = artifact.output
        assert replayed == original, f"Replay mismatch in {artifact.id}"
```

---

### I.2.3 — Mutation Replay Must Be Deterministic

**Invariant Statement:**  
When replaying a sequence of user mutations (corrections) against the base ResumeISR, applying the same mutation sequence produces identical output every time, in the same order, with the same timing.

**Rationale:**  
Mutations are user-driven corrections. They must be replayable to validate corrections and audit user changes. If mutations produce different results on replay, the audit trail becomes untrustworthy.

**Allowed Behavior:**
```python
# ✓ Replay mutation sequence
base_isr = load_artifact("resume_isr.json")
mutations = load_mutations("corrections_log.jsonl")

# Replay 1
result1 = apply_mutations(base_isr, mutations)

# Replay 2 (same mutations, same order)
result2 = apply_mutations(base_isr, mutations)

# Results must be identical
assert result1 == result2
```

**Forbidden Behavior:**
```python
# ✗ Nondeterministic mutation ordering
mutations_set = {mutation_a, mutation_b, mutation_c}
for m in mutations_set:  # Set iteration is nondeterministic
    apply_mutation(m)
# Result depends on iteration order

# ✗ Mutations with nondeterministic effects
def apply_mutation(m):
    if random.random() > 0.5:
        # Sometimes apply, sometimes don't
        validate_and_apply(m)

# ✗ Time-dependent mutation behavior
def apply_mutation(m):
    if time.time() % 2 == 0:
        aggressive_merge()
    else:
        conservative_split()
```

**Operational Consequence if Violated:**
- User cannot trust their own corrections
- Audit trail becomes non-auditable
- Support cannot diagnose correction issues
- Mutations become irreproducible
- Compliance/legal implications for data integrity

**Validation Point:**  
All mutation operations must:
1. Use total ordering (not set iteration)
2. Record complete mutation state (not delta)
3. Produce identical results when applied in same order
4. Include mutation replay tests in test suite

---

### I.2.4 — No Hidden Randomness Allowed

**Invariant Statement:**  
No component may use randomness, nondeterministic operations, or environment-dependent behavior in semantic reconstruction, confidence calculation, or decision-making logic.

**Rationale:**  
The system must be auditable and reproducible. Hidden randomness makes debugging impossible and breaks determinism invariant I.2.1.

**Explicitly Forbidden:**
- `random.random()`, `random.choice()`, `random.shuffle()`
- `np.random.*()` operations
- Non-sorted dictionary/set iteration
- Floating-point accumulation with precision drift
- Environment variables affecting semantic logic
- Timing-dependent conditionals
- Hash-based ordering
- Probabilistic thresholds

**Allowed Behavior:**
```python
# ✓ Deterministic sorting
entries = sorted(entries, key=lambda e: (e.page, e.bbox.y0))

# ✓ Fixed seeds (if randomness absolutely necessary)
random.seed(42)
shuffled = random.sample(items, k=len(items))

# ✓ Deterministic hashing with fixed seed
import hashlib
h = hashlib.sha256(b"content", usedforsecurity=False)
# Uses fixed salt, not system randomness

# ✓ Exact arithmetic
from decimal import Decimal
confidence = Decimal("1") / Decimal("3")  # Exact, deterministic
```

**Forbidden Behavior:**
```python
# ✗ System randomness
import random
selected = random.choice(candidates)  # Nondeterministic

# ✗ Timestamp-based logic
if time.time() % 2 > 1:
    apply_aggressive_merge()  # Timing-dependent

# ✗ Set-based ordering
candidates = {entry_a, entry_b, entry_c}
selected = list(candidates)[0]  # Order nondeterministic

# ✗ Probabilistic decisions
if random.random() < 0.5:
    merge_entries()  # Sometimes yes, sometimes no
```

**Operational Consequence if Violated:**
- Test failures are nondeterministic (fail on CI, pass locally)
- Replay produces different results
- Debugging becomes impossible ("random failure")
- System reliability becomes untestable
- Production becomes unpredictable

**Validation Point:**  
Static code analysis: search for `random.*`, `shuffle`, `choice`, environment variables in reconstruction logic. Any usage requires explicit exception with documented seed/determinism guarantee.

---

## INVARIANT CATEGORY 3: Localized Recomputation

### I.3.1 — Mutations Invalidate Only Bounded Neighborhoods

**Invariant Statement:**  
When a user corrects semantic structure (relabel, split, merge), recomputation must be localized to the affected region and immediately surrounding context. The system must NOT trigger full-document reprocessing.

**Rationale:**  
Full reprocessing after every correction makes the UI unusable (slow feedback loop). Localized recomputation keeps correction cost low and makes the system interactive.

**Recomputation Scopes:**

| Mutation Type | Recompute Region | Scope |
|---------------|------------------|-------|
| Relabel entry | Entry boundaries | ±2 entries + affected section |
| Split entry | Split point + adjacent | Affected entries only |
| Merge entries | Merged boundary | ±1 entry on each side |
| Move entry to section | Move boundaries | Source section ± 1, dest section ± 1 |
| Global relabel section | Section boundaries | Section only |

**Allowed Behavior:**
```python
# ✓ Relabel single entry: recompute entry + neighbors
def apply_relabel_mutation(entry_id, new_label):
    affected_entries = get_affected_entries(entry_id, radius=2)
    for e in affected_entries:
        recompute_semantic_confidence(e)
        recompute_ambiguity_flags(e)
    # Do NOT rerun extraction, heading detection, layout topology
    return updated_entries

# ✓ Split entry: recompute split point only
def apply_split_mutation(entry_id, split_at_span_index):
    (entry_left, entry_right) = split_entry(entry_id, split_at_span_index)
    recompute_semantic_confidence(entry_left)
    recompute_semantic_confidence(entry_right)
    # Do NOT recompute unrelated entries
    return (entry_left, entry_right)

# ✓ Merge entries: recompute merged result + neighbors
def apply_merge_mutation(entry_id_a, entry_id_b):
    merged_entry = merge_entries(entry_id_a, entry_id_b)
    recompute_semantic_confidence(merged_entry)
    for neighbor in get_neighbors(merged_entry, radius=1):
        recompute_semantic_confidence(neighbor)
    return merged_entry
```

**Forbidden Behavior:**
```python
# ✗ Full reconstruction after relabel
def apply_relabel_mutation_WRONG(entry_id, new_label):
    # Restart extraction
    extraction_stage()
    # Restart heading detection
    heading_detection_stage()
    # Restart section inference
    section_inference_stage()
    # This is FORBIDDEN - violates localization invariant

# ✗ Recompute unrelated entries
def apply_relabel_mutation_WRONG(entry_id, new_label):
    entry.label = new_label
    for e in all_entries:  # FORBIDDEN - touches all entries
        recompute_confidence(e)

# ✗ Trigger reading order recalculation
def apply_split_mutation_WRONG(entry_id, split_point):
    split_entry(entry_id, split_point)
    recalculate_reading_order()  # FORBIDDEN - global operation
```

**Operational Consequence if Violated:**
- Each correction becomes slow (full pipeline rerun)
- UI becomes unresponsive
- Users cannot efficiently make multiple corrections
- System becomes operationally impractical
- Correction workflow breaks

**Validation Point:**  
Every mutation handler must:
1. Declare affected region (entry IDs or span IDs)
2. Call only localized recomputation functions
3. Measure recomputation time (must be < 100ms for interactive response)
4. Log affected region size

---

### I.3.2 — No Full Document Reparse After Corrections

**Invariant Statement:**  
User corrections must never trigger re-running extraction, PDF parsing, or any stage of the reconstruction pipeline. Only derived semantic state is recomputed.

**Rationale:**  
Extraction artifacts are immutable evidence. Corrections cannot affect evidence. Reparsing would destroy the evidence/correction separation and waste computational resources.

**Allowed Operations:**
- Semantic relabeling (change entry_type, label candidates)
- Geometric queries (ask "which spans contain this region?")
- Confidence recalculation (update confidence scores)
- Ambiguity flag updates (mark overlaps as user-resolved)
- Section reassignment (move entry to different section)

**Forbidden Operations:**
```python
# ✗ Rerun extraction
def apply_correction_WRONG(mutation):
    from backend.extraction import extract_from_pdf
    extracted = extract_from_pdf(document.pdf_path)  # FORBIDDEN

# ✗ Rerun fragmentation
def apply_correction_WRONG(mutation):
    fragments = fragment_extraction(evidence_spans)  # FORBIDDEN

# ✗ Rerun heading detection
def apply_correction_WRONG(mutation):
    headings = detect_headings(fragments)  # FORBIDDEN

# ✗ Recalculate reading order
def apply_correction_WRONG(mutation):
    order = calculate_reading_order(spans)  # FORBIDDEN

# ✗ Rerun layout topology analysis
def apply_correction_WRONG(mutation):
    topology = analyze_layout_topology(spans)  # FORBIDDEN
```

**Allowed Behavior:**
```python
# ✓ Update semantic properties only
def apply_relabel_correction(entry_id, new_label):
    entry = get_entry(entry_id)
    entry.entry_type = new_label
    entry.applied_correction = correction_metadata
    return entry
    # EvidenceSpans unchanged
    # Extraction artifacts unchanged
    # Only semantic overlay modified

# ✓ Query geometry without reparsing
def apply_split_correction(entry_id, split_at_point):
    entry = get_entry(entry_id)
    split_spans = entry.span_ids[:split_point]
    remaining_spans = entry.span_ids[split_point:]
    # Queries evidence, does not modify or reparse
    return (split_spans, remaining_spans)

# ✓ Recalculate confidence from existing signals
def apply_merge_correction(entry_a_id, entry_b_id):
    entry_a = get_entry(entry_a_id)
    entry_b = get_entry(entry_b_id)
    merged = SemanticEntry(
        span_ids=entry_a.span_ids + entry_b.span_ids,
        # Recalculate confidence from combined spans
        confidence=recalculate_confidence(
            entry_a.span_ids + entry_b.span_ids
        )
    )
    return merged
```

**Operational Consequence if Violated:**
- Extraction artifacts become mutable (violates I.1.1)
- Replay becomes impossible (base state changes)
- Evidence/correction separation breaks
- Determinism cannot be maintained
- Provenance becomes corrupted

**Validation Point:**  
Code review: ensure all mutation handlers operate exclusively on semantic layer (Entry, Section, ConfidenceGraph) and never call extraction pipeline stages.

---

## INVARIANT CATEGORY 4: Semantic Mutation Boundaries

### I.4.1 — Parser Output Is Immutable Base State

**Invariant Statement:**  
The ResumeISR output from the pipeline (entries, sections, confidence scores) is the immutable base state. Subsequent modifications exist as a separate overlay layer.

**Rationale:**  
Preserving base state allows:
- Comparing parser proposal vs. corrected version
- Reverting corrections to original state
- Auditing what user changed
- Replaying correction history

**Base State Definition:**
```python
# ✓ Base ISR (immutable after pipeline completes)
base_isr = ResumeISR(
    document_id="...",
    entries=[
        SemanticEntry(
            id="entry_1",
            entry_type="experience",
            title="Software Engineer",
            section_candidates=[{"label": "Experience", "confidence": 0.85}],
            span_ids=[span_1, span_2, span_3],
            running_confidence=0.75
        )
    ],
    sections=[
        SemanticSection(
            id="section_1",
            label="Experience",
            entry_ids=["entry_1"]
        )
    ],
    timestamp=datetime.now(),
    model_config=ConfigDict(frozen=True)  # FROZEN
)
```

**Allowed Behavior:**
```python
# ✓ Store base state separately
artifact_store.save("base_isr", base_isr)

# ✓ Create mutation overlay
mutation_overlay = MutationOverlay(
    base_isr_id="base_isr",
    mutations=[
        SemanticMutation(
            type="relabel_entry",
            target_id="entry_1",
            old_label="experience",
            new_label="research"
        )
    ]
)

# ✓ Reconstruct corrected state from base + mutations
corrected_isr = reconstruct_from_base_and_mutations(
    base_isr,
    mutation_overlay.mutations
)

# ✓ Query original parser proposal
original_entry = base_isr.entries[0]
# Compare against corrected:
corrected_entry = corrected_isr.entries[0]
```

**Forbidden Behavior:**
```python
# ✗ In-place mutation of base ISR
base_isr.entries[0].entry_type = "research"  # Destroys base state

# ✗ Destructive replacement
base_isr.entries = corrected_entries  # Base state lost

# ✗ Clearing mutation history to "finalize"
base_isr.applied_corrections = []  # Audit trail destroyed

# ✗ Overwriting base ISR with corrected version
artifact_store.save("isr", corrected_isr)  # Original lost
```

**Operational Consequence if Violated:**
- Parser proposal becomes unrecoverable
- User cannot see what system originally proposed
- Undo/redo becomes impossible
- Audit cannot distinguish parser vs. user contribution
- Compliance issues (inability to prove correction necessity)

**Validation Point:**  
1. ResumeISR model must use `ConfigDict(frozen=True)` after pipeline completes
2. All artifact storage must preserve base_isr separately
3. Mutations must be stored as diff, not replacement
4. Tests must verify base_isr remains unchanged after corrections

---

### I.4.2 — User Corrections Exist As Overlay Mutations

**Invariant Statement:**  
All user-initiated changes to semantic structure are represented as immutable `SemanticMutation` objects stored in an append-only log, separate from the base ISR.

**Rationale:**  
Mutations as overlays provide:
- Full audit trail (who changed what, when)
- Replayability (apply mutations in order)
- Reversibility (undo by removing mutation)
- Conflict detection (detect overlapping changes)

**SemanticMutation Definition:**
```python
class SemanticMutation(BaseModel):
    """Immutable record of a semantic correction"""
    model_config = ConfigDict(frozen=True)
    
    id: UUID                          # Unique mutation ID
    base_isr_id: str                  # Which ISR this mutates
    type: str                         # "relabel", "split", "merge", etc.
    timestamp: datetime
    user_id: str
    
    # Type-specific payload
    target_entry_id: UUID | None      # For relabel, split, merge
    old_value: Any                    # Original state
    new_value: Any                    # Corrected state
    
    # Metadata
    applied_at: datetime
    rationale: str | None             # Why user made this change
    affected_region: list[UUID]       # Entry/span IDs affected
    
    # Deterministic history
    mutation_sequence_index: int      # Order in mutation log
```

**Allowed Behavior:**
```python
# ✓ Record mutation in append-only log
def apply_user_relabel(entry_id, new_label, user_id):
    mutation = SemanticMutation(
        id=uuid.uuid4(),
        base_isr_id=base_isr.id,
        type="relabel_entry",
        timestamp=datetime.now(),
        user_id=user_id,
        target_entry_id=entry_id,
        old_value=entry.entry_type,
        new_value=new_label,
        affected_region=[entry_id]
    )
    
    # ✓ Append to immutable log
    mutation_log.append(mutation)
    
    # ✓ Reconstruct semantic state
    corrected_state = apply_mutations(base_isr, mutation_log)
    
    return corrected_state

# ✓ Retrieve correction history
mutations = mutation_log.find_by_base_isr(base_isr_id)
for m in mutations:
    print(f"{m.timestamp}: {m.user_id} {m.type} {m.target_entry_id}")
```

**Forbidden Behavior:**
```python
# ✗ Modifying base ISR directly
base_isr.entries[0].entry_type = new_label  # No mutation record

# ✗ Losing mutation history
mutation_log.clear()  # Audit trail destroyed

# ✗ In-place mutation record update
mutation.old_value = new_old_value  # Rewrites history

# ✗ Merging mutations into base state
final_isr = merge_mutations_into_base(base_isr)
artifact_store.save("isr", final_isr)  # Original state lost
```

**Operational Consequence if Violated:**
- Audit trail becomes incomplete
- Undo/redo becomes impossible
- Cannot answer "what did user change?"
- Compliance violations (missing change history)
- Replay becomes non-deterministic

**Validation Point:**  
1. All mutation objects must be frozen (immutable)
2. Mutation log must be append-only (no deletion/modification)
3. Each mutation must reference base ISR ID
4. Mutations must be stored separately from base ISR
5. Tests must verify mutation log integrity

---

### I.4.3 — Derived Semantic State Is Recomputed From Mutations

**Invariant Statement:**  
The "current" or "corrected" semantic state is always recomputed from (base_isr + mutations), never stored in-place. At any time, the system can reconstruct the current state from immutable components.

**Rationale:**  
Recomputation from immutable sources ensures:
- No state divergence (current state is always derivable)
- Deterministic reconstruction (same mutations = same result)
- Full auditability (can trace any value back to mutation)
- Recovery from crashes (lost in-memory state can be rebuilt)

**Reconstruction Function Signature:**
```python
def reconstruct_semantic_state(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> ResumeISR:
    """
    Deterministically reconstruct current state from immutable base + mutations.
    """
    current_state = deepcopy(base_isr)  # Start from base
    
    for mutation in sorted(mutations, key=lambda m: m.mutation_sequence_index):
        current_state = apply_single_mutation(current_state, mutation)
    
    return current_state
```

**Allowed Behavior:**
```python
# ✓ Store base + mutations separately
artifact_store.save_base_isr("base_isr.json", base_isr)
mutation_log.append_all("mutations.jsonl", mutations)

# ✓ Reconstruct current state on demand
current_state = reconstruct_semantic_state(base_isr, mutations)

# ✓ Different views of same data
view_1 = reconstruct_semantic_state(base_isr, mutations[:5])
view_2 = reconstruct_semantic_state(base_isr, mutations[:10])
# view_1 is earlier state, view_2 is later state

# ✓ Verify reconstruction determinism
assert reconstruct(...) == reconstruct(...)  # Same result
```

**Forbidden Behavior:**
```python
# ✗ Storing current state in database
current_isr = reconstruct_semantic_state(base_isr, mutations)
db.save("current_isr", current_isr)  # Loses source of truth

# ✗ Modifying reconstructed state in-place
current_state = reconstruct_semantic_state(base_isr, mutations)
current_state.entries[0].confidence = 0.99  # Lost to next reconstruction

# ✗ Caching reconstructed state without versioning
cached_state = None
def get_current_state():
    global cached_state
    if cached_state is None:
        cached_state = reconstruct_semantic_state(...)
    return cached_state
    # If mutations added, cache is stale

# ✗ Storing state at both base and mutated levels
db.entries = base_isr.entries + mutation_derived_entries
# Dual storage → inconsistency
```

**Operational Consequence if Violated:**
- Current state becomes unreliable
- Mutations may not propagate to current view
- Crashes lose correction history
- Multiple "versions" of truth exist (inconsistency)
- Replay cannot validate correctness

**Validation Point:**  
1. All state queries must call `reconstruct_semantic_state()`
2. In-memory state must be regenerated after mutations
3. Tests must verify reconstruction idempotence:
   ```python
   state1 = reconstruct_semantic_state(base, mutations)
   state2 = reconstruct_semantic_state(base, mutations)
   assert state1 == state2
   ```

---

## INVARIANT CATEGORY 5: Confidence Explainability

### I.5.1 — Every Confidence Score Must Be Explainable

**Invariant Statement:**  
Every confidence, probability, or weighting value in the system must be traceable to explicit signal sources. Confidence must never be opaque or arise from black-box ranking.

**Rationale:**  
Users and auditors need to understand WHY the system made decisions. Opaque confidence erodes trust and makes debugging impossible.

**Confidence Definition:**
```python
@dataclass
class ExplainableConfidence:
    """Confidence with explicit signal sources"""
    value: float                      # 0.0-1.0
    signals: dict[str, float]         # Signal name → contribution
    thresholds: dict[str, float]      # Signal thresholds applied
    final_formula: str                # How signals combined
    
    # Rationale
    reasoning: str                    # Plain-text explanation
```

**Allowed Behavior:**
```python
# ✓ Document confidence signal sources
confidence = ExplainableConfidence(
    value=0.75,
    signals={
        "typography_alignment": 0.60,    # Font size, weight match
        "spacing_continuity": 0.65,      # Gap between entries
        "content_coherence": 0.80,       # Semantic continuity
        "visual_containment": 0.40       # Not in visual group
    },
    thresholds={
        "typography_alignment": 0.50,
        "spacing_continuity": 0.40,
        "content_coherence": 0.50,
        "visual_containment": 0.10       # Soft penalty
    },
    final_formula="0.6 * avg(signals) + 0.4 * weighted_sum",
    reasoning=(
        "Entry has strong typography and content match, but visual "
        "containment penalty applied because it crosses visual valley. "
        "Overall confidence 0.75 reflects good semantic signal but "
        "geometric uncertainty."
    )
)

# ✓ User can inspect confidence sources
print(confidence.reasoning)
# Output: "Entry has strong typography..."

# ✓ Auditor can verify calculation
assert confidence.value == compute_from_signals(confidence.signals)
```

**Forbidden Behavior:**
```python
# ✗ Opaque confidence (no source attribution)
entry.confidence = 0.75  # Where did 0.75 come from?

# ✗ Black-box ranking
entry.confidence = neural_net_score(entry_features)
# System cannot explain the score

# ✗ Hidden combination of signals
confidence = heuristic_weighting(
    param_a, param_b, param_c
)  # Weights and combination unknown

# ✗ Unexplained threshold crossing
if confidence > 0.7:
    accept_entry()
else:
    reject_entry()
# Why is threshold 0.7? What does it mean?
```

**Operational Consequence if Violated:**
- Users distrust low-confidence entries
- Cannot debug why entries were grouped
- Auditors cannot validate correctness
- No basis for improving heuristics
- Corrections become arbitrary

**Validation Point:**  
1. Every confidence value must have corresponding `ExplainableConfidence` object
2. Code review: search for assignments like `x.confidence = number` without explanation
3. Tests must verify signal attribution:
   ```python
   assert confidence.signals.keys() == expected_signal_names
   ```

---

### I.5.2 — Confidence Requires Signal Provenance

**Invariant Statement:**  
Each signal contributing to a confidence score must be traceable to specific, named decision logic or observation. Signals must not be aggregated without explicit attribution.

**Rationale:**  
Signals are the "evidence" for confidence. Provenance answers "what fact does this signal measure?"

**Allowed Signal Types:**

| Signal Name | Measures | Source | Example |
|-------------|----------|--------|---------|
| `typography_alignment` | Font size/weight consistency | Typography analyzer | Fonts match within 10% |
| `spacing_continuity` | Gap uniformity | Spacing profile | Gaps in 15-25pt range |
| `content_coherence` | Semantic similarity | Text analyzer | Role keywords present |
| `visual_containment` | Geometric grouping | Valley detection | No valley crossed |
| `reading_order_sequence` | Top-to-bottom order | Reading order | Y-coordinates increasing |
| `line_breaking` | Text wrapping patterns | Line analyzer | Consistent line lengths |
| `role_entity_density` | Named entities per span | Entity extractor | Title/org/date density |

**Allowed Behavior:**
```python
# ✓ Name signals by what they measure
signals = {
    "typography_alignment": measure_font_consistency(spans),
    "spacing_continuity": measure_gap_uniformity(spans),
    "content_coherence": measure_semantic_similarity(spans),
    "visual_containment": measure_geometric_grouping(spans)
}

# ✓ Document signal measurement method
signal_provenance = {
    "typography_alignment": {
        "method": "FontSizeAnalyzer.compute_consistency_score",
        "input": "span_list",
        "output": "float [0, 1]",
        "measurement": "stdev(font_sizes) / mean(font_sizes)"
    }
}

# ✓ Aggregate signals with named formula
confidence = aggregate_signals(
    signals=signals,
    weights={
        "typography_alignment": 0.25,
        "spacing_continuity": 0.30,
        "content_coherence": 0.35,
        "visual_containment": 0.10
    },
    formula="weighted_average"
)
```

**Forbidden Behavior:**
```python
# ✗ Unnamed signal
signals = {
    "x": 0.75,           # What is x?
    "y": 0.60            # What is y?
}

# ✗ Opaque aggregation
confidence = (signal_a * 0.3 + signal_b * 0.2 + ...) / 0.5
# Formula buried in code, unclear why weights chosen

# ✗ Unmeasured signal
signals = {
    "magic_score": 0.80  # How computed? Unknown.
}

# ✗ Signal with unclear source
confidence = aggregate([a, b, c], unknown_weights)
```

**Operational Consequence if Violated:**
- Cannot debug why score is high/low
- Cannot improve signals (don't know what they measure)
- Cannot reuse signals in other contexts
- Auditors cannot validate measurement

**Validation Point:**  
1. Every signal must have documentation: name, measurement method, range, meaning
2. Code review: search for unexplained numeric aggregations
3. Tests must verify signal names are consistent across codebase

---

### I.5.3 — Ambiguity Must Be Surfaced Explicitly

**Invariant Statement:**  
When multiple interpretations of an entry are valid with similar confidence, the system must explicitly flag ambiguity. Ambiguity is NOT hidden; it is surfaced to the user.

**Rationale:**  
Users need to know when the system is uncertain. Hiding ambiguity leads to silent corruption.

**Ambiguity Thresholds:**

| Scenario | Condition | Action |
|----------|-----------|--------|
| **Clear case** | Top confidence > 0.80, gap > 0.15 to next | No ambiguity flag |
| **Borderline** | Top confidence 0.60-0.80, gap < 0.15 | Flag ambiguity |
| **Multiple valid** | Top 3 candidates within 0.10 of each other | Flag ambiguity |
| **Impossible to decide** | Top 2 candidates within 0.05 | Flag as parser refusal |

**Allowed Behavior:**
```python
# ✓ Detect ambiguity and surface it
entry_candidates = [
    {"type": "experience", "confidence": 0.68},
    {"type": "education", "confidence": 0.62},
    {"type": "research", "confidence": 0.58}
]

# Gaps: 0.68-0.62=0.06, 0.62-0.58=0.04 (both < 0.15)
if is_ambiguous(entry_candidates, threshold=0.15):
    entry.ambiguity_flags = [
        "multiple_valid_interpretations",
        "confidence_margin_too_small"
    ]
    entry.candidate_labels = entry_candidates
    # User can see all options and choose

# ✓ Parser refusal
if confidence_margin < 0.05:
    entry.status = "parser_uncertain"
    entry.requires_human_review = True
    entry.candidate_labels = entry_candidates
    # System explicitly refuses to decide
```

**Forbidden Behavior:**
```python
# ✗ Hidden ambiguity
entry_candidates = [
    {"type": "experience", "confidence": 0.68},
    {"type": "education", "confidence": 0.62}
]
# Margin 0.06 < 0.15, but don't flag ambiguity
entry.entry_type = "experience"  # Hides that education is almost equally likely

# ✗ Forced certainty
if len(candidates) > 1:
    # Just pick one, don't surface ambiguity
    entry.entry_type = candidates[0]["type"]

# ✗ Suppressing candidate labels
entry.section_candidates = candidates  # Computed but hidden from user
# User sees only chosen label, unaware of alternatives
```

**Operational Consequence if Violated:**
- User makes decisions based on false certainty
- Silent misclassification (user doesn't know entry is ambiguous)
- Audit cannot identify uncertain entries for review
- Corrections miss opportunities for clarification

**Validation Point:**  
1. Every entry with ambiguity must have non-empty `ambiguity_flags` list
2. UI must display candidate labels when ambiguity flagged
3. Tests must verify ambiguity detection:
   ```python
   assert has_ambiguity_flag(entry) if confidence_margin < 0.15
   ```

---

## INVARIANT CATEGORY 6: Ambiguity Honesty

### I.6.1 — Ambiguity Is Legitimate, Not Parser Failure

**Invariant Statement:**  
When a resume entry can be validly interpreted in multiple ways (e.g., teaching fellowship as both education AND employment), the parser acknowledges this as legitimate ambiguity, not as a parsing failure to overcome.

**Rationale:**  
Resumes genuinely contain ambiguous entities. Examples:
- "Teaching Fellowship" (research? education? employment?)
- "Clinical Residency" (training? employment? education?)
- "Research Assistant" (internship? student? employee?)

Ambiguity is inherent in domain structure, not parser weakness. Forcing certainty produces silent corruption.

**Allowed Behavior:**
```python
# ✓ Acknowledge legitimate ambiguity
entry = SemanticEntry(
    text="Teaching Fellowship at MIT",
    entry_type="education",  # Best guess
    section_candidates=[
        {"label": "Education", "confidence": 0.65},
        {"label": "Experience", "confidence": 0.60},
        {"label": "Research", "confidence": 0.58}
    ],
    ambiguity_flags=[
        "academic_role_overlap",
        "employment_education_boundary_ambiguous",
        "multidimensional_entity"
    ]
)

# ✓ User can inspect and resolve
user_choice = ui.show_ambiguity_dialog(entry)
# User selects "Education" or "Experience" or "Both"

# ✓ Record user decision as metadata
mutation = SemanticMutation(
    type="resolve_ambiguity",
    target_entry_id=entry.id,
    user_choice="education",
    rationale="User indicated this was primarily academic"
)
```

**Forbidden Behavior:**
```python
# ✗ Treat ambiguity as parser failure
if len(candidates) > 1:
    # "Fix" ambiguity by picking highest confidence
    entry.entry_type = candidates[0]["type"]
    # Result looks confident but user is unaware of alternatives

# ✗ Suppress ambiguity flags
entry.ambiguity_flags = []  # Remove evidence of ambiguity

# ✗ Force binary classification
entry.entry_type = "experience"  # But equally valid as "education"
# Decision is arbitrary, user cannot know

# ✗ Autonomous ambiguity resolution
if ambiguous(entry):
    entry.entry_type = resolve_with_heuristic(entry)
    # System made decision user didn't authorize
```

**Operational Consequence if Violated:**
- User sees false confidence in ambiguous entries
- System makes arbitrary decisions user doesn't see
- Corrections appear unnecessary ("system already got it right")
- Audit cannot distinguish ambiguity from misclassification
- Domain knowledge (what makes entry ambiguous) is hidden

**Validation Point:**  
1. Every multi-candidate entry must have explicit `ambiguity_flags`
2. Code review: search for single-choice assignment when multiple candidates exist
3. Tests must verify ambiguous entries are surfaced:
   ```python
   assert entry.ambiguity_flags if len(candidates) > 1
   ```

---

### I.6.2 — Parser May Refuse Certainty

**Invariant Statement:**  
When the parser cannot confidently assign semantic structure (confidence < threshold or ambiguity > threshold), the parser may return a "parser uncertain" state rather than forcing a decision.

**Rationale:**  
Forced decisions lead to silent corruption. Refusal is correct behavior when evidence is insufficient.

**Parser Refusal Conditions:**

| Condition | Action |
|-----------|--------|
| Confidence margin < 0.05 (top two candidates too close) | Return parser uncertain |
| Ambiguity flags > 2 (multiple overlaps detected) | Return parser uncertain |
| Visual containment conflict (geometric + semantic signals contradict) | Return parser uncertain |
| Required fields missing (title OR org) | Return parser uncertain |
| Span count mismatch with role detection | Return parser uncertain |

**Allowed Behavior:**
```python
# ✓ Refuse certainty when evidence insufficient
entry = analyze_entry(spans)

if entry.confidence < 0.60 or len(entry.ambiguity_flags) > 2:
    return SemanticEntry(
        id=entry_id,
        entry_type=None,  # No choice
        status="parser_uncertain",
        requires_human_review=True,
        candidate_labels=[
            {"label": "experience", "confidence": 0.62},
            {"label": "education", "confidence": 0.59}
        ],
        human_review_reason=(
            "Confidence margin 0.03 too small to decide. "
            "Flags: academic_role_overlap, employment_education_ambiguous"
        )
    )

# ✓ User explicitly resolves in UI
user_choice = ui.resolve_uncertain_entry(entry)
correction = SemanticMutation(
    type="resolve_parser_uncertain",
    target_entry_id=entry.id,
    user_choice=user_choice
)
```

**Forbidden Behavior:**
```python
# ✗ Force decision when uncertain
if confidence < 0.60:
    entry.entry_type = candidates[0]["type"]  # Arbitrary choice

# ✗ Hide parser uncertainty
entry.status = "success"  # But entry_type is guessed

# ✗ Autonomously resolve parser uncertainty
if parser_uncertain(entry):
    entry = apply_heuristic_resolution(entry)
    # User unaware system made autonomous decision

# ✗ Suppress refusal in output
# Drop uncertain entries from final output
uncertain_entries = filter(lambda e: e.status != "parser_uncertain", entries)
# Pretend parser is more confident than it is
```

**Operational Consequence if Violated:**
- System appears overconfident
- User cannot identify uncertain entries for review
- Corrections appear unnecessary ("system decided")
- Audit shows entries marked as certain but actually guessed
- User trust erodes when "certain" entries are wrong

**Validation Point:**  
1. Every entry with status="parser_uncertain" must have `requires_human_review=True`
2. UI must prominently display uncertain entries
3. Final output must include uncertain entries (not filtered)
4. Tests must verify refusal conditions:
   ```python
   assert entry.status == "parser_uncertain" if confidence_margin < 0.05
   ```

---

### I.6.3 — Multiple Valid Interpretations May Coexist

**Invariant Statement:**  
When semantic ambiguity is legitimate, multiple entry interpretations may be stored simultaneously with explicit labels. No forced binary choice.

**Rationale:**  
Some entries are genuinely multi-dimensional. The system should preserve all valid interpretations, not choose one arbitrarily.

**Coexistence Example:**

```python
# Teaching Fellowship can be viewed as all three
entry = SemanticEntry(
    text="Teaching Fellowship at MIT",
    interpretations=[
        {
            "label": "Education",
            "rationale": "Fellowship is academic training credential",
            "confidence": 0.65
        },
        {
            "label": "Experience",
            "rationale": "Fellowship is work performed",
            "confidence": 0.60
        },
        {
            "label": "Research",
            "rationale": "Fellowship includes research component",
            "confidence": 0.58
        }
    ]
)
```

**Allowed Behavior:**
```python
# ✓ Store multiple valid interpretations
entry.interpretations = [
    InteractionLabel(label="Education", confidence=0.65),
    InteractionLabel(label="Experience", confidence=0.60),
    InteractionLabel(label="Research", confidence=0.58)
]

# ✓ User can select single or multiple
if user_choice == "both_education_and_experience":
    entry.final_labels = ["Education", "Experience"]
    # System preserves all user selections

# ✓ Query entry by any interpretation
entries_in_education = filter(
    lambda e: "Education" in e.final_labels,
    all_entries
)
```

**Forbidden Behavior:**
```python
# ✗ Force binary choice
entry.entry_type = "Education"  # Discard valid "Experience" interpretation

# ✗ Choose highest confidence without user input
entry.entry_type = sorted_by_confidence(interpretations)[0]

# ✗ Suppress alternative interpretations
entry.candidate_labels = [top_candidate]  # Hide others

# ✗ Assume user selected one means user rejected others
if user_selected_education:
    entry.interpretations = ["Education"]  # Wrong: user didn't explicitly reject others
```

**Operational Consequence if Violated:**
- Valid interpretations are lost
- User forced into arbitrary binary choice
- Corrections miss opportunity to capture multidimensional entity
- Resume structure becomes artificially simplified
- Domain accuracy suffers

**Validation Point:**  
1. Coexistence requires explicit user choice or explicit ambiguity flag
2. UI must allow multi-select for ambiguous entries
3. Tests must verify coexistence:
   ```python
   assert len(entry.final_labels) >= 1 if ambiguous
   ```

---

## INVARIANT CATEGORY 7: Human Correction Priority

### I.7.1 — Correction Cost Minimization Is Primary

**Invariant Statement:**  
The system must be optimized for minimal correction cost. Corrections must be fast, local, and reversible. Every correction workflow design decision must prioritize user efficiency.

**Rationale:**  
Interactive correction requires low latency. Full reprocessing makes correction impractical. The UI must respond in < 100ms to user actions.

**Correction Operations Must Meet:**

| Operation | Max Latency | Method |
|-----------|------------|--------|
| Relabel entry | 50ms | Update semantic type only |
| Split entry | 100ms | Duplicate entry, adjust span lists |
| Merge entries | 100ms | Combine span lists, recalculate confidence |
| Move entry to section | 75ms | Update section reference |
| Undo correction | 25ms | Remove mutation from log |
| Batch corrections | 200ms | Apply multiple mutations atomically |

**Allowed Behavior:**
```python
# ✓ Fast relabel (no recomputation)
def relabel_entry(entry_id, new_label) -> dict:
    entry = get_entry(entry_id)
    entry.entry_type = new_label
    # Store as mutation, do NOT recompute
    mutation = SemanticMutation(...)
    mutation_log.append(mutation)
    return {"status": "ok", "latency_ms": 15}

# ✓ Fast split (duplicate + adjust spans)
def split_entry(entry_id, split_point) -> tuple:
    entry = get_entry(entry_id)
    left_spans = entry.span_ids[:split_point]
    right_spans = entry.span_ids[split_point:]
    
    left_entry = duplicate_entry(entry, left_spans)
    right_entry = duplicate_entry(entry, right_spans)
    # Do NOT re-extract or re-detect headings
    return (left_entry, right_entry)  # Latency ~50ms

# ✓ Fast undo (remove mutation)
def undo_correction(mutation_id) -> None:
    mutation_log.remove_by_id(mutation_id)
    # Reconstruct state without that mutation
    # Latency < 25ms (no recomputation)
```

**Forbidden Behavior:**
```python
# ✗ Full pipeline rerun on correction
def relabel_entry_WRONG(entry_id, new_label):
    run_extraction_stage()      # ~2 seconds
    run_heading_detection()     # ~1 second
    run_reconstruction()        # ~3 seconds
    # Latency: 6+ seconds (UNACCEPTABLE)

# ✗ Expensive validation on every correction
def split_entry_WRONG(entry_id, split_point):
    validate_all_spans()        # Checks every span
    recalculate_reading_order() # Global operation
    optimize_layout()           # Expensive
    # Latency: 500+ ms (TOO SLOW)

# ✗ Forcing user to wait for background process
def apply_correction_WRONG(mutation):
    # Start background job
    async_job = spawn_recomputation(mutation)
    # Don't return until job done
    wait_for_job(async_job)
    # User blocked for entire recomputation
```

**Operational Consequence if Violated:**
- Users cannot make rapid corrections
- UI becomes unresponsive
- Workflow breaks down (corrections take 10+ seconds each)
- Frustration → abandonment of correction UI
- System becomes operationally impractical

**Validation Point:**  
1. Performance tests for all correction operations (must be < 100ms)
2. Profile code: identify and eliminate slow operations in mutation path
3. E2E test: time complete correction workflow, verify < 500ms for 5 corrections

---

### I.7.2 — User Edits Override Parser Proposals

**Invariant Statement:**  
When a user corrects an entry, their correction becomes authoritative. The parser output is no longer the source of truth for that entry. User corrections are never overridden by parser re-proposals.

**Rationale:**  
Humans are ultimate semantic authority. System must never second-guess user corrections.

**Allowed Behavior:**
```python
# ✓ User relabels entry
user_correction = SemanticMutation(
    type="relabel_entry",
    target_entry_id="entry_1",
    new_label="research"
)

# ✓ Correction stored with metadata
mutation_log.append(user_correction)

# ✓ Final state reflects user correction
final_state = reconstruct_from_base_and_mutations(base_isr, mutations)
assert final_state.entries[0].label == "research"

# ✓ Parser proposals never override user corrections
# Even if re-running reconstruction, corrections persist
new_base = rerun_extraction(pdf)  # New base ISR
merged_state = apply_old_mutations_to_new_base(
    new_base,
    old_mutations  # User corrections carried forward
)
assert merged_state.entries[0].label == "research"  # Correction persists
```

**Forbidden Behavior:**
```python
# ✗ Parser override after user correction
user_correction = relabel_entry("entry_1", "research")
# ... later, parser re-proposal:
entry.label = "experience"  # Parser overwrites user choice

# ✗ Losing correction on re-extraction
corrections = user_applies_many_corrections()
new_extraction = rerun_pipeline()  # New base ISR
# Corrections lost in new base
final = construct_final_isr(new_extraction)
# Doesn't include old corrections

# ✗ Weak confidence triggering re-proposal
if entry.confidence < 0.50:
    # Even though user corrected it
    suggest_different_label()  # FORBIDDEN: user already decided
```

**Operational Consequence if Violated:**
- User corrections are unreliable
- System re-proposes after user corrects
- User must re-correct same entry repeatedly
- Trust in system erodes
- Workflow becomes frustrating

**Validation Point:**  
1. Every user correction must be stored immutably
2. Code review: search for any code that overwrites user-corrected fields
3. Tests must verify correction persistence:
   ```python
   correction = relabel_entry(entry_id, "research")
   assert get_corrected_state().entries[0].label == "research"
   ```

---

### I.7.3 — Correction Locality Is Critical

**Invariant Statement:**  
User corrections must affect only the corrected entry and immediately surrounding context (±2 entries). Corrections must never trigger full-document re-examination.

**Rationale:**  
Localized impact enables fast feedback. Global re-examination makes corrections slow and breaks I.7.1 (correction cost minimization).

**Correction Locality Rules:**

| Operation | Affected Region | Excluded |
|-----------|-----------------|----------|
| Relabel entry | Entry ± 2 neighbors | All other entries |
| Split entry | Split point ± 1 | Non-adjacent entries |
| Merge entries | Merged result ± 1 | Non-adjacent entries |
| Move to section | Source section ± 1, dest section ± 1 | Other sections |

**Allowed Behavior:**
```python
# ✓ Relabel affects only entry + neighbors
def apply_relabel(entry_id, new_label):
    affected = get_entry_and_neighbors(entry_id, radius=2)
    for e in affected:
        recalculate_confidence(e)
        recalculate_ambiguity_flags(e)
    # Do NOT touch other entries

# ✓ Split affects split point only
def apply_split(entry_id, split_point):
    (left, right) = split_entry(entry_id, split_point)
    recalculate_confidence(left)
    recalculate_confidence(right)
    for neighbor in get_adjacent_entries((left, right)):
        recalculate_confidence(neighbor)
    # Do NOT touch distant entries

# ✓ Move affects only boundary entries
def apply_move_to_section(entry_id, dest_section):
    source_section = get_section(entry_id)
    affected = (
        get_entries_in_section(source_section, limit=1) +
        get_entries_in_section(dest_section, limit=1)
    )
    for e in affected:
        recalculate_confidence(e)
```

**Forbidden Behavior:**
```python
# ✗ Relabel triggers full reconstruction
def apply_relabel_WRONG(entry_id, new_label):
    run_extraction_stage()
    run_heading_detection()
    run_section_inference()
    run_ownership_assignment()
    # FORBIDDEN: affects entire document

# ✗ Split re-examines all entries
def apply_split_WRONG(entry_id, split_point):
    split_entry(entry_id, split_point)
    for entry in all_entries:  # FORBIDDEN: every entry
        recalculate_confidence(entry)

# ✗ Move re-ranks all sections
def apply_move_WRONG(entry_id, dest_section):
    move_entry(entry_id, dest_section)
    for section in all_sections:  # FORBIDDEN: every section
        optimize_section_ordering()
```

**Operational Consequence if Violated:**
- Corrections become slow (violates I.7.1)
- Unrelated entries change after user correction
- User cannot predict correction impact
- Workflow becomes unpredictable
- System becomes unusable for multi-correction sessions

**Validation Point:**  
1. Every mutation handler must declare affected region
2. Recomputation must respect region boundaries
3. Tests must verify locality:
   ```python
   affected = apply_correction(entry_id, new_label)
   unaffected = all_entries - affected
   assert unaffected remains unchanged
   ```

---

## INVARIANT CATEGORY 8: Provenance Preservation

### I.8.1 — Semantic Objects Retain Evidence Lineage

**Invariant Statement:**  
Every SemanticEntry, SemanticSection, and derived semantic object maintains an immutable reference chain back to the EvidenceSpans that support it. Lineage is never severed or rewritten.

**Rationale:**  
Lineage answers "why did the system group these spans?" If lineage is lost, the system cannot explain or debug decisions.

**Lineage Chain:**

```
EvidenceSpan (immutable)
    ↓
    └─→ ContinuationReconstructor groups spans
            ↓
            └─→ CandidateEntryGroup
                    ↓
                    └─→ EntryReconstructor promotes to
                            ↓
                            └─→ SemanticEntry (references span_ids)
                                    ↓
                                    └─→ SectionInferenceEngine groups entries
                                            ↓
                                            └─→ SemanticSection (references entry_ids)
```

**Allowed Behavior:**
```python
# ✓ Entry retains span references
entry = SemanticEntry(
    id=entry_uuid,
    span_ids=[span_1_id, span_2_id, span_3_id],  # IMMUTABLE REFERENCE
    provenance={
        "source": "continuation_reconstructor",
        "grouping_method": "momentum_walk",
        "base_spans": [span_1_id, span_2_id, span_3_id]  # Original spans
    }
)

# ✓ User correction preserves lineage
correction = SemanticMutation(
    type="relabel_entry",
    target_entry_id=entry.id,
    old_label="experience",
    new_label="research"
    # span_ids UNCHANGED
)

corrected_entry = SemanticEntry(
    id=entry.id,
    span_ids=[span_1_id, span_2_id, span_3_id],  # SAME spans
    entry_type="research",  # ONLY field changed
    provenance=entry.provenance  # SAME provenance
)

# ✓ Query lineage
spans = get_spans_for_entry(entry_id)
assert len(spans) == 3
```

**Forbidden Behavior:**
```python
# ✗ Severing lineage during split
original_entry.span_ids = [span_1_id, span_2_id, span_3_id]
split_entry_1.span_ids = [span_1_id]
split_entry_2.span_ids = [span_2_id, span_3_id]
# But provenance still claims all three
split_entry_1.provenance = original_entry.provenance  # WRONG

# ✗ Losing span references during merge
merged_entry = SemanticEntry(
    span_ids=[]  # LOST reference to original spans
)

# ✗ Rewriting provenance
entry.provenance["source"] = "user_override"  # Hides original source

# ✗ Orphaning spans
entry.span_ids = []  # Spans exist but not referenced
# Entry has no lineage to evidence
```

**Operational Consequence if Violated:**
- Cannot ask "why were these spans grouped?"
- Cannot validate entry correctness against evidence
- Audit cannot trace decisions
- Replay cannot verify reconstruction logic
- System loses explainability

**Validation Point:**  
1. Every SemanticEntry must have non-empty `span_ids`
2. Every span must be referenced by exactly one entry
3. Tests must verify lineage:
   ```python
   for entry in entries:
       spans = get_spans(entry.span_ids)
       assert len(spans) == len(entry.span_ids)
   ```

---

### I.8.2 — Mutations Preserve Ancestry

**Invariant Statement:**  
When a user corrects an entry (split, merge, relabel), the mutation object must preserve references to all ancestor spans and the original entry. The mutation chain must remain complete and inspectable.

**Rationale:**  
Ancestry answers "what was the original state?" Full ancestry enables undo/redo and audit trails.

**Mutation Ancestry Chain:**
```
Original Entry
    ↓
    └─→ Split Mutation (creates left + right, references original)
            ↓
            ├─→ Left Entry (references original via mutation)
            └─→ Right Entry (references original via mutation)
                    ↓
                    └─→ Relabel Left Entry (references original via mutation chain)
                            ↓
                            └─→ Final Left Entry
```

**Allowed Behavior:**
```python
# ✓ Split mutation preserves ancestry
split_mutation = SemanticMutation(
    id=split_mutation_uuid,
    type="split_entry",
    target_entry_id=original_entry.id,
    old_value=original_entry,  # Complete original
    new_value=(left_entry, right_entry),  # New state
    mutation_sequence_index=5
)

# ✓ Left entry references original via mutation
left_entry = SemanticEntry(
    id=left_entry_uuid,
    span_ids=[span_1_id, span_2_id],
    parent_mutation_id=split_mutation.id,  # Ancestry reference
    provenance={
        "source": "split_mutation",
        "original_entry_id": original_entry.id,
        "base_spans": [span_1_id, span_2_id]
    }
)

# ✓ Later relabel preserves entire ancestry
relabel_mutation = SemanticMutation(
    type="relabel_entry",
    target_entry_id=left_entry.id,
    parent_mutation_id=split_mutation.id,  # Chain to split
    ancestry=[original_entry.id, left_entry.id]  # Full history
)

# ✓ Query ancestry
ancestry = trace_entry_ancestry(left_entry)
# Returns: [original_entry, left_entry, relabeled_left_entry]
```

**Forbidden Behavior:**
```python
# ✗ Losing original entry reference
left_entry = SemanticEntry(
    id=left_entry_uuid,
    span_ids=[span_1_id, span_2_id],
    # parent_mutation_id missing — lost connection to split
    # original entry_id missing — cannot trace back
)

# ✗ Severing mutation chain
if mutation.type == "split_entry":
    # Don't record parent_mutation_id in new entries
    # Creates orphaned mutations

# ✗ Rewriting mutation history
mutation_log[2].target_entry_id = different_entry_id
# Changed mutation after creation

# ✗ Compacting mutations to lose detail
compacted_mutation = SemanticMutation(
    type="multi_operation",  # Collapsed several mutations
    # Lost individual split/merge/relabel details
)
```

**Operational Consequence if Violated:**
- Undo/redo becomes unreliable (missing parent references)
- Audit trail breaks (gaps in mutation chain)
- Cannot trace entry history
- Replay becomes fragile (ancestry links corrupted)
- Compliance issues (incomplete change history)

**Validation Point:**  
1. Every mutation must have `parent_mutation_id` (or be root)
2. All mutations must be stored immutably
3. Tests must verify ancestry:
   ```python
   mutations = trace_mutation_ancestry(entry_id)
   assert all mutations are consecutive in sequence
   ```

---

### I.8.3 — Replay History Remains Inspectable

**Invariant Statement:**  
All artifacts (base ISR, mutations, reconstructed state) must be available for inspection. The complete history of reconstruction and mutations must be queryable and reproducible.

**Rationale:**  
Inspectability enables debugging and validation. Hidden state makes the system untrustworthy.

**Inspectable Artifacts:**

| Artifact | Content | Mutability |
|----------|---------|-----------|
| base_isr | Parser output | Frozen (I.4.1) |
| mutations.log | User corrections | Append-only |
| trace.jsonl | Pipeline events | Append-only |
| reconstructed_state | Current state | Derived (I.4.3) |
| failure_report | Failure classification | Write-once |

**Allowed Behavior:**
```python
# ✓ Query base ISR
base = artifact_store.load_base_isr(document_id)
print(base.entries[0].entry_type)  # Original parser choice

# ✓ Query mutations
mutations = artifact_store.load_mutations(document_id)
for m in mutations:
    print(f"{m.timestamp}: {m.type} on {m.target_entry_id}")

# ✓ Reconstruct historical state
state_at_mutation_5 = reconstruct_from_base_and_mutations(
    base,
    mutations[:5]  # Only first 5 mutations
)

# ✓ Inspect trace events
trace = artifact_store.load_trace(document_id)
for event in trace:
    if event.type == "continuation_extended":
        print(f"Extended at span {event.metadata['span_id']}")

# ✓ Validate reconstruction
final_state = reconstruct_from_base_and_mutations(base, mutations)
assert final_state == artifact_store.load_final_state(document_id)
```

**Forbidden Behavior:**
```python
# ✗ Deleting artifacts
artifact_store.delete_base_isr(document_id)  # Loses original state

# ✗ Compacting trace to reduce storage
trace = artifact_store.load_trace(document_id)
compressed = compress_trace(trace)  # Loses detail
artifact_store.save_trace(document_id, compressed)

# ✗ Overwriting mutations with "finalized" version
final_state = reconstruct_from_base_and_mutations(base, mutations)
artifact_store.save_mutations(document_id, [])  # Mutations deleted
artifact_store.save_final_state(document_id, final_state)
# Cannot replay history anymore

# ✗ Hiding intermediate reconstructions
# Only show final state, hide intermediate steps
artifact_store.save_only_final(document_id, final_state)
```

**Operational Consequence if Violated:**
- Cannot debug reconstruction process
- Audit trail becomes incomplete
- Replay cannot be validated
- History becomes inaccessible
- Compliance violations (missing records)

**Validation Point:**  
1. All artifacts must be persisted (immutable)
2. Queries must not modify artifacts
3. Tests must verify inspectability:
   ```python
   assert load_base_isr(doc_id) == base_saved_at_creation
   assert load_mutations(doc_id) has all corrections
   ```

---

## INVARIANT CATEGORY 9: Architectural Boundedness

### I.9.1 — No Recursive Semantic Propagation

**Invariant Statement:**  
The system explicitly forbids recursive or chained semantic inference. No component may make semantic decisions based on other components' semantic decisions without explicit data flow.

**Rationale:**  
Recursive propagation creates unpredictable behavior:
- Decisions compound through layers
- Errors amplify (error in one layer breaks downstream)
- System becomes opaque (reasoning path unclear)
- Debugging becomes intractable

**Forbidden Patterns:**

```python
# ✗ FORBIDDEN: Recursive semantic inference
def infer_section_type(entries):
    """Infer section label from entry types"""
    # This is WRONG because entry_type depends on evidence analysis
    # and now section_type depends on entry_type
    # This creates dependency chain:
    # Evidence → Entry Type → Section Type
    # Errors compound: if entry type wrong, section type wrong
    inferred_types = [infer_entry_type(e) for e in entries]
    return majority_vote(inferred_types)

# ✗ FORBIDDEN: Chained confidence propagation
entry.confidence = 0.75
section.confidence = entry.confidence * 0.9  # Degraded copy
document.confidence = section.confidence * 0.9  # Further degraded
# Confidence now detached from signal sources (violates I.5.1)

# ✗ FORBIDDEN: Cross-layer correction propagation
user_corrects_entry_type(entry, new_type)
section.label = infer_section_from_entry(entry)  # Cascading change
document.section_ordering = optimize_from_sections(sections)  # Cascading
# User made 1 correction, 3 things changed (unpredictable)
```

**Allowed Behavior:**
```python
# ✓ Flat, explicit data flow (no recursion)
# Layer 1: Evidence analysis
entries = []
for span in spans:
    role = detect_role_from_span(span)  # Direct evidence → role
    confidence = calculate_confidence_from_signals(span, role)
    entry = SemanticEntry(role=role, confidence=confidence)
    entries.append(entry)

# Layer 2: Section grouping (reads entries, NOT entry decisions)
sections = []
for entry in entries:
    section_label = classify_section_from_entry_content(entry)
    # Classification based on entry CONTENT, not entry decisions
    section = SemanticSection(label=section_label)
    sections.append(section)

# No cascading: entry decision does NOT affect section decision

# ✓ User correction is localized (I.7.3)
user_corrects_entry_type(entry, "research")
# ONLY entry changes, section NOT re-inferred
# Section remains "Experience" unless user explicitly changes it
```

**Operational Consequence if Violated:**
- User makes 1 correction, 10 things change unpredictably
- Debugging impossible ("why did section change?")
- Undo/redo broken (cannot track cascading changes)
- System becomes uncontrollable
- Trust erodes

**Validation Point:**  
1. Code review: search for functions that make semantic decisions based on other semantic decisions
2. Dependency graph: components must not form cycles or chains
3. Tests: each layer must be testable independently

---

### I.9.2 — No Unrestricted Graph Search

**Invariant Statement:**  
The system forbids unrestricted semantic graph search, beam search, or probabilistic inference over global state. All decisions must be local and bounded.

**Rationale:**  
Unrestricted search:
- Explodes exponentially (combinatorial explosion)
- Produces different results each run (non-deterministic)
- Cannot be debugged (too many paths)
- Becomes uncontrollable

**Forbidden Patterns:**

```python
# ✗ FORBIDDEN: Beam search over entries
def optimize_all_entries(entries):
    """Try all possible entry groupings, keep best"""
    all_groupings = generate_all_groupings(entries)  # Exponential!
    scored = [(grouping, score(grouping)) for grouping in all_groupings]
    best = max(scored, key=lambda x: x[1])  # Global optimization
    return best[0]

# ✗ FORBIDDEN: Graph search over semantic space
def find_best_structure(entries, sections):
    """Search all possible assignments of entries to sections"""
    graph = SemanticGraph(entries, sections)
    best_path = graph_search(
        start=initial_state,
        goal=semantic_consistency,
        heuristic=learned_heuristic  # Opaque heuristic
    )  # Search over exponential space
    return best_path

# ✗ FORBIDDEN: Iterative refinement until convergence
def semantic_optimization_loop():
    state = initial_state
    for iteration in range(100):
        state = apply_refinement_heuristics(state)
        if converged(state):
            break
    return state
    # Convergence unpredictable, different runs different results
```

**Allowed Behavior:**
```python
# ✓ Bounded, local decisions (no search)
def reconstruct_entries(spans):
    """Local continuation walk, no global search"""
    entries = []
    for anchor in find_anchors(spans):
        entry = extend_from_anchor(anchor)  # Greedy, bounded walk
        entries.append(entry)
    return entries
    # No backtracking, no search, deterministic

# ✓ Stateless composition (not iterative refinement)
def build_sections(entries):
    sections = []
    for entry in entries:
        section = classify_entry_to_section(entry)  # Stateless
        sections.append(section)
    return sections
    # Each entry processed once, no iteration

# ✓ Greedy with explicit bounds
def extend_from_anchor(anchor_span):
    current_entry = [anchor_span]
    for candidate_span in span_queue:
        if should_add_to_entry(current_entry, candidate_span):
            current_entry.append(candidate_span)
        else:
            break  # Greedy: stop when no fit, don't backtrack
    return SemanticEntry(span_ids=current_entry)
```

**Operational Consequence if Violated:**
- Exponential runtime (system hangs on large documents)
- Non-deterministic results (violates I.2.1)
- Unpredictable corrections (violates I.7.1)
- Debugging impossible (too many inference paths)
- System becomes unusable

**Validation Point:**  
1. Code review: search for loops over "all possibilities" or exponential generation
2. Performance tests: runtime must not explode with input size
3. Tests: identical inputs must produce identical results every time

---

### I.9.3 — Autonomous Ontology Optimization Forbidden

**Invariant Statement:**  
The system explicitly forbids autonomous semantic reoptimization, ontology learning, or automatic schema tuning. The entry/section/role taxonomy is fixed and user-controlled only.

**Rationale:**  
Autonomous optimization:
- Makes system behavior unpredictable
- Breaks determinism (learned parameters drift)
- Makes debugging impossible (cannot reproduce)
- Erodes user control

**Forbidden Patterns:**

```python
# ✗ FORBIDDEN: Learning section categories
def learn_section_taxonomy(examples):
    """Automatically infer which sections exist"""
    taxonomy = clustering.cluster_entries(examples)
    # New sections created automatically
    # Different runs produce different taxonomies
    return taxonomy

# ✗ FORBIDDEN: Optimizing confidence weights
def tune_confidence_weights(historical_data):
    """Learn weights that best predict user corrections"""
    best_weights = bayesian_optimization(loss_function, historical_data)
    confidence_weights = best_weights  # Update globally
    # System behavior changes based on learned parameters

# ✗ FORBIDDEN: Autonomous penalty tuning
def auto_calibrate_penalties():
    """Adjust penalty thresholds based on performance"""
    for penalty_name in penalty_names:
        penalty_thresholds[penalty_name] = optimize_threshold(penalty_name)
    # Thresholds drift over time
    # Non-deterministic (different data → different thresholds)
```

**Allowed Behavior:**
```python
# ✓ Fixed, documented taxonomy
SECTION_TYPES = {
    "Personal Details",
    "Education",
    "Experience",
    "Skills",
    "Projects",
    "Certifications"
}

# ✓ Fixed confidence formula
def calculate_confidence(signals):
    return (
        0.25 * signals["typography"] +
        0.30 * signals["spacing"] +
        0.35 * signals["content"] +
        0.10 * signals["visual_containment"]
    )
    # Weights are documented, fixed, not learned

# ✓ Fixed thresholds in code
CONFIDENCE_THRESHOLD = 0.60  # Document why 0.60
AMBIGUITY_THRESHOLD = 0.15   # Document why 0.15
# Thresholds don't change based on data
```

**Operational Consequence if Violated:**
- System behavior changes unpredictably
- User cannot understand why decisions change
- Determinism broken (violates I.2.1)
- Debugging impossible (parameters drift)
- Production becomes unreliable

**Validation Point:**  
1. Code review: search for dynamic parameter updates or learning
2. Tests: confirm weights/thresholds are compile-time constants
3. Regression: compare two runs weeks apart, confirm identical behavior

---

### I.9.4 — Global Probabilistic Inference Forbidden

**Invariant Statement:**  
The system forbids global probabilistic inference, probabilistic graphical models, belief propagation, or factor graph inference over the entire document.

**Rationale:**  
Global probabilistic systems:
- Are non-deterministic (different random seeds = different results)
- Are opaque (cannot explain decisions)
- Are expensive (exponential inference)
- Violate determinism (I.2.1)

**Forbidden Patterns:**

```python
# ✗ FORBIDDEN: Probabilistic graphical model
class SemanticGraphicalModel:
    def __init__(self, spans):
        self.graph = build_factor_graph(spans)  # Global model
        self.vars = add_variables(self.graph)  # Entry, section, role vars
        self.factors = add_factors(self.graph)  # Evidence factors

    def infer(self):
        return belief_propagation(self.graph)  # Global inference
        # Non-deterministic (depends on convergence)
        # Opaque (explain why this distribution?)

# ✗ FORBIDDEN: Hidden Markov Model over entries
def viterbi_decode(spans):
    """Most likely sequence of entry states"""
    model = HiddenMarkovModel(emission_probs, transition_probs)
    best_path = model.viterbi(spans)  # Global optimization
    return best_path

# ✗ FORBIDDEN: Markov Random Field over document
def infer_semantic_structure(document):
    mrf = MarkovRandomField(nodes=document.spans, edges=geometric_proximity)
    inference = infer_mrf(mrf, num_samples=1000)  # Sampling inference
    return inference  # Non-deterministic
```

**Allowed Behavior:**
```python
# ✓ Local, stateless scoring (no global model)
def score_continuation(current_span, next_span):
    """Local score for adding next_span to entry"""
    spacing_score = calculate_spacing_score(current_span, next_span)
    typography_score = calculate_typography_score(current_span, next_span)
    content_score = calculate_content_score(current_span, next_span)
    
    combined = 0.3 * spacing_score + 0.4 * typography_score + 0.3 * content_score
    return combined
    # Local, deterministic, explainable

# ✓ Greedy walk with local decisions (no global inference)
def reconstruct_entry(anchor_span, span_queue):
    entry = [anchor_span]
    for candidate_span in span_queue:
        score = score_continuation(entry[-1], candidate_span)
        if score > 0.25:  # Threshold
            entry.append(candidate_span)
        else:
            break
    return entry
```

**Operational Consequence if Violated:**
- Non-deterministic results (violates I.2.1)
- Opaque decisions (violates I.5.1)
- Expensive inference (violates I.7.1 — slow corrections)
- Unpredictable behavior (user cannot understand)
- System becomes untrustworthy

**Validation Point:**  
1. Code review: forbid imports of probabilistic libraries (PyMC, Stan, etc.) in core logic
2. Tests: run 10 times, verify identical results
3. Performance: confirm no exponential inference

---

## VIOLATION REPORTING & ENFORCEMENT

### How to Report Invariant Violations

If you discover code that violates an invariant:

1. **Identify the invariant** (e.g., "I.1.1 — EvidenceSpan Objects Are Write-Once")
2. **Describe the violation** (e.g., "Code modifies span.text after extraction")
3. **Assess severity**:
   - 🔴 **Critical**: Breaks determinism or provenance
   - 🟠 **High**: Silent corruption risk
   - 🟡 **Medium**: Architectural weakness
4. **File issue** in repository with invariant reference

### Validation Checklist

Before merging code:

- [ ] No EvidenceSpan mutations
- [ ] All confidence values have signal sources
- [ ] Mutations preserved as immutable overlays
- [ ] Corrections don't trigger full reprocessing
- [ ] Ambiguity surfaces explicitly
- [ ] Mutations stored in append-only log
- [ ] No recursive semantic inference
- [ ] No unrestricted search
- [ ] No autonomous parameter tuning
- [ ] Determinism tests pass (10 identical runs)
- [ ] All corrections < 100ms latency

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF INVARIANTS.md**
