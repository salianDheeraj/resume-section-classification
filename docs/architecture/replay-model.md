# Replay Model — Event Sourcing and Deterministic History

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all replay and artifact operations  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the replay model: how the system ensures deterministic replay of all semantic operations, maintains complete audit trails, and guarantees state reproducibility.

The replay model is the foundation for debugging, validation, and compliance.

---

## Core Principle: Event Sourcing

The system uses **immutable event sourcing**:

```
┌─────────────────────────────────────────────────────────────────┐
│ Events (immutable, append-only)                                 │
├─────────────────────────────────────────────────────────────────┤
│ 1. EXTRACTION_COMPLETE(spans=[...], metadata={...})             │
│ 2. CONTINUATION_EXTENDED(anchor=span_id, group_id=..., conf=...) │
│ 3. ENTRY_PROMOTED(group_id, entry_id, type=...)               │
│ 4. SECTION_ASSIGNED(entry_id, section=...)                     │
│ 5. USER_CORRECTION(type=relabel, entry_id, old=X, new=Y)       │
│ 6. MUTATION_APPLIED(mutation_id, timestamp, sequence_index)    │
└─────────────────────────────────────────────────────────────────┘
           ↓
       Replay Event Log
           ↓
┌─────────────────────────────────────────────────────────────────┐
│ State (derived from events)                                     │
├─────────────────────────────────────────────────────────────────┤
│ • ResumeISR (after extraction + reconstruction)                 │
│ • DerivedSemanticState (after mutations)                        │
│ • AmbiguityGraph, ConfidenceGraph (computed)                    │
└─────────────────────────────────────────────────────────────────┘
```

Key principle: **State is never stored directly. State is always recomputed from events.**

---

## Event Log Structure

### Event Envelope

Every event has a standard envelope:

```python
@dataclass
class Event(BaseModel):
    """Standard event envelope"""
    model_config = ConfigDict(frozen=True)  # Immutable
    
    # Identity
    event_id: UUID                          # Unique event ID
    event_type: str                         # Type name (e.g., "extraction_complete")
    sequence_number: int                    # Position in log
    
    # Timing
    timestamp: datetime
    
    # Payload
    payload: dict                           # Event-specific data
    
    # Provenance
    source: str                             # Component that generated event
    source_version: str                     # Component version
    
    # Reproducibility
    determinism_hash: str                   # Hash of event for validation
```

### Event Log File

Events are stored in an append-only, line-delimited JSON file:

```
artifact_store/{document_id}/
    └── event_log.jsonl
        (One JSON object per line, never truncated)
```

Each line is a complete, immutable Event object.

### Event Types

| Event Type | Payload | Stage |
|-----------|---------|-------|
| `extraction_complete` | spans, metadata | Extraction |
| `continuation_extended` | anchor, group, confidence | Reconstruction |
| `entry_promoted` | group_id, entry_id, type | Reconstruction |
| `section_assigned` | entry_id, section | Reconstruction |
| `reconstruction_complete` | resume_isr snapshot | Reconstruction |
| `user_correction` | type, target, old, new | User input |
| `mutation_applied` | mutation_id, sequence | Mutation |
| `mutation_replayed` | mutation_id, outcome | Replay |
| `state_divergence_detected` | expected, actual | Validation |

---

## Replay Guarantees

### Guarantee 1: Deterministic Replay

```
Given:
  • Original event log E1, E2, ..., En
  • Replay algorithm R()
  
Then:
  R(E1..En) on Run 1 == R(E1..En) on Run 2 == R(E1..En) on Run 3
  
For ALL runs, replay produces identical state.
```

**Implementation**:

```python
def replay_from_events(
    event_log: list[Event]
) -> ResumeISR:
    """
    Deterministically reconstruct state from events.
    
    Properties:
      - Deterministic: same events → same output
      - Replayable: can call multiple times
      - Idempotent: calling twice is same as calling once
    """
    # Start from empty state
    state = EmptySemanticState()
    
    # Replay events in order (sequence_number enforced)
    for event in sorted(event_log, key=lambda e: e.sequence_number):
        # Each event handler is deterministic
        state = apply_event_deterministically(state, event)
    
    return state
```

### Guarantee 2: No State Divergence

```
Guarantee: After replaying same event log twice,
           computed state is byte-for-byte identical.
           
           Divergence = critical bug
```

**Validation**:

```python
def validate_replay_no_divergence(
    event_log: list[Event]
) -> None:
    """Validate replay produces no state divergence"""
    
    # Replay 1
    state1 = replay_from_events(event_log)
    hash1 = hashlib.sha256(state1.model_dump_json().encode()).hexdigest()
    
    # Replay 2
    state2 = replay_from_events(event_log)
    hash2 = hashlib.sha256(state2.model_dump_json().encode()).hexdigest()
    
    # Compare
    if hash1 != hash2:
        raise DivergenceError(
            f"Replay produced different states!\n"
            f"  Replay 1: {hash1}\n"
            f"  Replay 2: {hash2}\n"
            f"This indicates non-deterministic replay logic."
        )
```

### Guarantee 3: No Nondeterministic Replay Paths

```
Guarantee: Replay takes only one path through logic.
           No branching based on:
             • Randomness
             • Time
             • Environment variables
             • System state
           
           Nondeterministic paths = critical bug
```

**Forbidden in Replay**:

```python
# ✗ FORBIDDEN: Randomness
if random.random() > 0.5:
    apply_event_v1()
else:
    apply_event_v2()

# ✗ FORBIDDEN: Time-dependent logic
if time.time() % 2 == 0:
    apply_aggressive()
else:
    apply_conservative()

# ✗ FORBIDDEN: Environment-dependent
if os.environ.get("REPLAY_MODE") == "fast":
    apply_fast_path()
else:
    apply_normal_path()

# ✗ FORBIDDEN: Set iteration (nondeterministic order)
for entry_id in entry_dict:  # Order depends on dict hash
    apply_entry_event(entry_id)
```

**Correct**:

```python
# ✓ CORRECT: Deterministic logic
for entry_id in sorted(entry_ids):  # Explicit sort
    apply_entry_event(entry_id)

# ✓ CORRECT: No time-dependent logic
state = apply_event(state, event)  # Same logic always

# ✓ CORRECT: No randomness
if confidence > threshold:  # Deterministic condition
    accept_entry()
```

---

## Mutation Replay

### Mutation Replay Order

Mutations must be replayed in strict sequence order:

```python
def replay_mutations_in_order(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> DerivedSemanticState:
    """
    Replay mutations in strict order.
    """
    # Verify sequence integrity
    for i, mutation in enumerate(mutations):
        if mutation.mutation_sequence_index != i:
            raise SequenceError(
                f"Sequence gap at index {i}: "
                f"expected {i}, got {mutation.mutation_sequence_index}"
            )
    
    # Replay in order (sorted by sequence, which should be identity)
    current_state = deepcopy(base_isr)
    
    for mutation in sorted(mutations, key=lambda m: m.mutation_sequence_index):
        current_state = apply_mutation_deterministically(
            current_state,
            mutation,
            base_isr  # Keep base immutable
        )
    
    return current_state
```

### Mutation Determinism

Each mutation application must be deterministic:

```python
def apply_mutation_deterministically(
    current_state: DerivedSemanticState,
    mutation: SemanticMutation,
    base_isr: ResumeISR
) -> DerivedSemanticState:
    """
    Apply mutation deterministically (no randomness, no branches).
    """
    if mutation.type == "relabel_entry":
        # Look up entry (deterministic: ID-based)
        entry = current_state.get_entry(mutation.target_entry_id)
        
        # Validate old_value matches (deterministic: equality check)
        if entry.entry_type != mutation.old_value:
            raise ValidationError(
                f"Entry type mismatch: expected {mutation.old_value}, "
                f"got {entry.entry_type}"
            )
        
        # Create new state (deterministic: field replacement)
        new_entry = replace(entry, entry_type=mutation.new_value)
        updated_state = replace_entry_in_state(current_state, new_entry)
        
        # Recompute affected entries (deterministic: sorted order)
        for entry_id in sorted(mutation.affected_region):
            e = updated_state.get_entry(entry_id)
            if e:
                e.running_confidence = recalculate_confidence(e, base_isr)
        
        return updated_state
```

### Mutation Idempotence

Applying same mutation twice is forbidden (prevented by sequence index):

```python
# Sequence index enforcement prevents re-application
mutation1 = SemanticMutation(mutation_sequence_index=0, ...)
mutation2 = SemanticMutation(mutation_sequence_index=0, ...)
# mutation2 rejected: sequence index 0 already taken
```

---

## Replay Snapshots

### Snapshot Purpose

Snapshots are periodic checkpoints for performance optimization (not required for correctness).

```
Event Log:
  Events 0-100
  Events 101-200      Snapshot after event 200
  Events 201-300      ← Can replay from snapshot instead of event 0
  Events 301-400
```

### Snapshot Definition

```python
@dataclass
class ReplaySnapshot(BaseModel):
    """Snapshot of state at specific event sequence"""
    model_config = ConfigDict(frozen=True)
    
    # Identity
    snapshot_id: UUID
    event_sequence_at_snapshot: int        # Last event included
    
    # State
    state_at_snapshot: DerivedSemanticState
    base_isr_at_snapshot: ResumeISR        # Also snapshot base
    
    # Validation
    events_hash: str                       # Hash of events 0..N
    state_hash: str                        # Hash of state
    
    # Metadata
    created_at: datetime
    reason: str                            # Why snapshot taken
```

### Snapshot Usage

```python
def replay_from_snapshot(
    snapshot: ReplaySnapshot,
    subsequent_events: list[Event]
) -> ResumeISR:
    """
    Replay from snapshot instead of from beginning.
    """
    # Verify snapshot validity
    if snapshot.events_hash != compute_events_hash(events[:snapshot.event_sequence_at_snapshot]):
        raise SnapshotError("Snapshot hash mismatch — snapshot is corrupted")
    
    # Start from snapshot state
    current_state = deepcopy(snapshot.state_at_snapshot)
    
    # Replay subsequent events only
    for event in subsequent_events:
        current_state = apply_event_deterministically(current_state, event)
    
    return current_state
```

### Snapshot Invariants

1. **Snapshot is read-only**: Once created, never modified
2. **Snapshot includes full state**: No delta snapshots
3. **Snapshot hash is verified**: Corruption detected
4. **Snapshots are optional**: System works without them (slower)

---

## Provenance Retention

### Provenance Chain

Every derived value must maintain lineage to evidence:

```
EvidenceSpan (ID: span_123)
    ↑ referenced by
CandidateEntryGroup (ID: group_456)
    ↑ promoted by
SemanticEntry (ID: entry_789, span_ids: [span_123, ...])
    ↑ modified by
SemanticMutation (ID: mut_abc, target: entry_789)
    ↑ resulting in
DerivedSemanticEntry (ID: entry_789, mutations_applied: [mut_abc])
```

### Provenance Queries

```python
def trace_provenance(
    entry_id: UUID,
    base_isr: ResumeISR,
    mutations: list[SemanticMutation],
    event_log: list[Event]
) -> dict:
    """
    Trace entry lineage to evidence.
    """
    # Find entry in base ISR
    base_entry = base_isr.get_entry(entry_id)
    
    # Trace mutations applied
    entry_mutations = [m for m in mutations if m.target_entry_id == entry_id]
    
    # Trace events that created this entry
    creation_event = next(e for e in event_log if e.payload.get("entry_id") == entry_id)
    
    # Trace evidence (spans)
    spans = base_isr.get_spans(base_entry.span_ids)
    
    return {
        "entry_id": entry_id,
        "base_entry": base_entry,
        "creation_event": creation_event,
        "applied_mutations": entry_mutations,
        "underlying_spans": [
            {"span_id": s.id, "text": s.text, "page": s.page}
            for s in spans
        ]
    }
```

---

## Audit Trail

### Complete Audit Log

The audit trail is the immutable record of all operations:

```
artifact_store/{document_id}/
    ├── event_log.jsonl                 # All events (extraction + mutations)
    ├── trace_log.jsonl                 # Detailed operation traces
    ├── access_log.jsonl                # Who accessed what, when
    └── divergence_log.jsonl            # Any detected divergences
```

### Audit Queries

```python
def audit_entry_history(
    entry_id: UUID,
    document_id: str,
    artifact_store: ArtifactStore
) -> list[AuditRecord]:
    """
    Retrieve complete audit trail for entry.
    """
    # Load all events
    event_log = artifact_store.load_event_log(document_id)
    
    # Filter events for this entry
    entry_events = [
        e for e in event_log
        if entry_id in str(e.payload)  # Simplistic; could be more specific
    ]
    
    return [
        {
            "timestamp": e.timestamp,
            "event_type": e.event_type,
            "payload": e.payload,
            "source": e.source
        }
        for e in entry_events
    ]
```

---

## Divergence Detection

### What is Divergence?

State divergence occurs when replaying events produces different results at different times.

```
Time T1: replay(events) → state_A (hash: 0x123...)
Time T2: replay(events) → state_B (hash: 0x456...)  ← DIVERGENCE!

This indicates nondeterministic replay logic.
```

### Divergence Prevention

```python
def validate_determinism_in_logic(
    function_to_validate,
    test_inputs: list[Any]
) -> None:
    """
    Run function multiple times, verify identical output.
    """
    results = []
    for _ in range(10):
        result = function_to_validate(test_inputs)
        results.append(hashlib.sha256(str(result).encode()).hexdigest())
    
    # All hashes must be identical
    unique_hashes = set(results)
    if len(unique_hashes) > 1:
        raise DeterminismError(
            f"Function produced {len(unique_hashes)} different outputs "
            f"on identical input: {unique_hashes}"
        )
```

### Divergence Recovery

If divergence detected:

1. **Log divergence**: Record both outputs
2. **Halt replay**: Stop processing, don't corrupt state
3. **Alert operator**: Operator intervention required
4. **Investigate**: Find source of nondeterminism

```python
def handle_divergence(
    event_log: list[Event],
    expected_state: DerivedSemanticState,
    actual_state: DerivedSemanticState,
    artifact_store: ArtifactStore
) -> None:
    """
    Handle detected state divergence.
    """
    # Log divergence
    divergence_record = {
        "timestamp": datetime.now(),
        "expected_hash": hash_state(expected_state),
        "actual_hash": hash_state(actual_state),
        "event_log_length": len(event_log),
        "expected_state": expected_state.model_dump(),
        "actual_state": actual_state.model_dump(),
        "divergence_analysis": {
            "different_entry_count": compute_diff_entries(expected_state, actual_state),
            "different_confidence_count": compute_diff_confidences(expected_state, actual_state)
        }
    }
    
    artifact_store.append_divergence_log(divergence_record)
    
    # Alert
    raise DivergenceError(
        f"State divergence detected! Expected {divergence_record['expected_hash']}, "
        f"got {divergence_record['actual_hash']}. "
        f"Divergence logged for investigation."
    )
```

---

## Replay Testing

### Determinism Test

Every component with replay logic must have a determinism test:

```python
def test_entry_confidence_determinism():
    """Verify entry confidence calculation is deterministic"""
    spans = create_test_spans()
    entry = create_test_entry(spans)
    
    # Calculate confidence 10 times
    confidences = []
    for _ in range(10):
        conf = calculate_entry_confidence(spans, base_isr)
        confidences.append(conf.final_value)
    
    # All confidences must be identical
    assert all(c == confidences[0] for c in confidences), \
        f"Entry confidence is nondeterministic: {confidences}"
```

### Full Replay Test

```python
def test_full_replay_determinism():
    """Verify complete replay pipeline is deterministic"""
    # Load real document
    document_id = "test_doc_001"
    event_log = load_event_log(document_id)
    base_isr = load_base_isr(document_id)
    mutations = load_mutations(document_id)
    
    # Replay 5 times
    results = []
    for i in range(5):
        state = replay_from_events(event_log)
        current_state = replay_mutations_in_order(base_isr, mutations)
        results.append(hash_state(current_state))
    
    # All replays must produce identical results
    assert len(set(results)) == 1, \
        f"Replay is nondeterministic: {results}"
```

---

## Performance: Replay vs. Live Computation

### Trade-offs

| Operation | Live | Replay |
|-----------|------|--------|
| Time | Slow (recompute full pipeline) | Fast (from snapshot) |
| Space | Live (current state only) | Heavy (all events stored) |
| Correctness | Actual | Cached (must be validated) |
| Use Case | Real-time | Debugging, audit, validation |

### Hybrid Approach

```python
# Strategy: Use snapshots + incremental replay
def get_state_efficiently(
    document_id: str,
    target_event_sequence: int | None = None
) -> DerivedSemanticState:
    """
    Get state efficiently using snapshots when available.
    """
    artifact_store = ArtifactStore()
    
    # Load latest snapshot (if exists)
    snapshots = artifact_store.list_snapshots(document_id)
    if snapshots:
        latest_snapshot = snapshots[-1]
        
        # If target is before snapshot, use earlier snapshot or full replay
        if target_event_sequence and target_event_sequence < latest_snapshot.event_sequence_at_snapshot:
            return replay_from_events(
                artifact_store.load_event_log(document_id)[:target_event_sequence]
            )
        
        # Load events since snapshot
        all_events = artifact_store.load_event_log(document_id)
        events_since_snapshot = all_events[latest_snapshot.event_sequence_at_snapshot:]
        
        # Replay from snapshot
        return replay_from_snapshot(latest_snapshot, events_since_snapshot)
    
    # No snapshot: full replay
    event_log = artifact_store.load_event_log(document_id)
    if target_event_sequence:
        event_log = event_log[:target_event_sequence]
    
    return replay_from_events(event_log)
```

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF replay-model.md**
