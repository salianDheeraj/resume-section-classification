# Mutation Runtime — Semantic Correction Lifecycle

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all mutation handlers  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the lifecycle, validation, and execution model for user-driven semantic corrections (mutations). It defines how corrections propagate through the system while maintaining determinism, localization, and evidence immutability.

---

## Core Principle: One User Action = One Mutation

Every user correction in the UI creates exactly one immutable `SemanticMutation` object. The mutation captures the old state, new state, and complete metadata. Mutations are never split, merged, or modified.

```
User Action (UI)           One-to-One           SemanticMutation (immutable)
├─ Relabel entry      →    Mapping    →    ├─ type: "relabel_entry"
├─ Split entry        →                    ├─ old_value: parser output
├─ Merge entries      →                    ├─ new_value: corrected output
├─ Move entry         →                    └─ ...metadata...
└─ Resolve ambiguity  →
```

---

## SemanticMutation Lifecycle

### Phase 1: Mutation Creation

**When**: User completes correction in UI

**Input**: 
- User action (type, target, new value)
- Current base ISR (source of old_value)
- Timestamp

**Output**: 
- Immutable SemanticMutation object

**Procedure**:

```python
def create_mutation_from_user_action(
    action: UserCorrectionAction,
    base_isr: ResumeISR,
    mutation_log: MutationLog,
    user_id: str
) -> SemanticMutation:
    """
    Convert user action to immutable mutation record.
    """
    # Determine sequence index (next in line)
    next_sequence = len(mutation_log.mutations)
    
    # Look up old value from base ISR
    old_value = retrieve_from_base(action.target_id, base_isr)
    
    # Compute affected region
    affected_region = compute_affected_region(
        action.type,
        action.target_id,
        action.new_value
    )
    
    # Create immutable mutation
    mutation = SemanticMutation(
        id=uuid.uuid4(),
        base_isr_id=base_isr.document_id,
        mutation_sequence_index=next_sequence,
        type=action.type,
        timestamp=datetime.now(),
        user_id=user_id,
        target_entry_id=action.target_id if action.type.startswith("entry") else None,
        target_section_id=action.target_id if action.type.startswith("section") else None,
        old_value=old_value,
        new_value=action.new_value,
        affected_region=affected_region,
        parent_mutation_id=mutation_log.mutations[-1].id if mutation_log.mutations else None,
        ancestry=[m.id for m in mutation_log.mutations] + [uuid.uuid4()]  # This mutation's ID
    )
    
    return mutation
```

**Authority**: 
- Source of truth for old_value is base_isr ONLY
- Never use cached/UI state for old_value (may be stale)
- Never use derived state (may be out-of-date)

**Validation**: 
- old_value MUST match base_isr
- If mismatch: reject mutation, return error

```python
def validate_mutation_old_value(mutation: SemanticMutation, base_isr: ResumeISR) -> bool:
    """Verify old_value matches base ISR"""
    retrieved_value = retrieve_from_base(mutation.target_entry_id, base_isr)
    if retrieved_value != mutation.old_value:
        raise ValidationError(
            f"Mutation references old_value={mutation.old_value}, "
            f"but base_isr shows {retrieved_value}. "
            f"Mutation rejected (base state changed)."
        )
    return True
```

### Phase 2: Mutation Storage

**When**: Immediately after creation

**Input**: 
- Immutable SemanticMutation

**Output**: 
- Mutation appended to log, persisted to disk

**Procedure**:

```python
def store_mutation(
    mutation: SemanticMutation,
    document_id: str,
    artifact_store: ArtifactStore
) -> None:
    """
    Append mutation to immutable log.
    """
    # Load current mutation log
    mutation_log = artifact_store.load_mutations(document_id)
    
    # Validate sequence index
    if mutation.mutation_sequence_index != len(mutation_log.mutations):
        raise SequenceError(
            f"Expected sequence {len(mutation_log.mutations)}, "
            f"got {mutation.mutation_sequence_index}. "
            f"Concurrent mutation detected."
        )
    
    # Append to log
    mutation_log.mutations.append(mutation)
    
    # Persist to disk (append-only file)
    artifact_store.append_mutation(document_id, mutation)
```

**Atomicity**: 
- Append is atomic (single write operation)
- If write fails, mutation rejected (not partially stored)
- On retry, sequence index recalculated

**Immutability**: 
- Once appended, mutation is immutable
- Never modified, deleted, or reordered
- Log is append-only

### Phase 3: Affected Region Computation

**When**: During mutation creation (Phase 1)

**Purpose**: Determine which entries need recomputation after mutation

**Rules**:

| Mutation Type | Affected Region | Radius | Details |
|---------------|-----------------|--------|---------|
| `relabel_entry` | Entry + neighbors | ±2 | Entry and 2 neighbors on each side |
| `split_entry` | Split point ± 1 | 1 | Both parts + adjacent entries |
| `merge_entries` | Merged boundary | 1 | Merged result + neighbors |
| `move_entry` | Both sections | varies | Source section ± 1, dest section ± 1 |
| `resolve_ambiguity` | Entry only | 0 | Just the resolved entry |
| `restore_parser_proposal` | Entry only | 0 | Just the restored entry |

**Computation**:

```python
def compute_affected_region(
    mutation_type: str,
    target_entry_id: UUID,
    new_value: Any,
    base_isr: ResumeISR
) -> list[UUID]:
    """
    Compute entry IDs affected by this mutation.
    """
    affected = set()
    target_entry = base_isr.get_entry(target_entry_id)
    
    if mutation_type == "relabel_entry":
        # Entry ± 2
        affected.add(target_entry_id)
        neighbors = get_adjacent_entries(target_entry, radius=2, base_isr=base_isr)
        affected.update(neighbors)
    
    elif mutation_type == "split_entry":
        # Both parts (will be created)
        affected.add(target_entry_id)
        adjacent = get_adjacent_entries(target_entry, radius=1, base_isr=base_isr)
        affected.update(adjacent)
    
    elif mutation_type == "merge_entries":
        # Both entries + neighbors
        merge_target = new_value["merge_with_entry_id"]
        affected.add(target_entry_id)
        affected.add(merge_target)
        adjacent1 = get_adjacent_entries(target_entry, radius=1, base_isr=base_isr)
        adjacent2 = get_adjacent_entries(base_isr.get_entry(merge_target), radius=1, base_isr=base_isr)
        affected.update(adjacent1)
        affected.update(adjacent2)
    
    elif mutation_type == "move_entry":
        # Source section ± 1, dest section ± 1
        old_section = target_entry.section_candidates[0]["label"]
        new_section = new_value["new_section"]
        
        old_section_entries = base_isr.get_entries_in_section(old_section)
        new_section_entries = base_isr.get_entries_in_section(new_section)
        
        affected.update(get_boundary_entries(old_section_entries, radius=1))
        affected.update(get_boundary_entries(new_section_entries, radius=1))
    
    else:  # resolve_ambiguity, restore_parser_proposal
        affected.add(target_entry_id)
    
    return list(affected)
```

### Phase 4: Validation

**When**: Before reconstruction (Phase 5)

**Purpose**: Ensure mutation is well-formed and doesn't violate constraints

**Checks**:

```python
def validate_mutation(
    mutation: SemanticMutation,
    base_isr: ResumeISR,
    current_state: DerivedSemanticState
) -> bool:
    """
    Validate mutation before applying.
    """
    # Check 1: old_value matches base ISR
    retrieved = retrieve_from_base(mutation.target_entry_id, base_isr)
    if retrieved != mutation.old_value:
        raise ValidationError(f"old_value mismatch")
    
    # Check 2: target exists
    if not base_isr.has_entry(mutation.target_entry_id):
        raise ValidationError(f"target entry {mutation.target_entry_id} not found")
    
    # Check 3: new_value is valid for mutation type
    if mutation.type == "relabel_entry":
        if not is_valid_entry_type(mutation.new_value):
            raise ValidationError(f"invalid entry type {mutation.new_value}")
    
    elif mutation.type == "split_entry":
        if not (0 < mutation.new_value["split_point"] < len(mutation.old_value.span_ids)):
            raise ValidationError(f"split_point out of bounds")
    
    elif mutation.type == "merge_entries":
        merge_target_id = mutation.new_value.get("merge_with_entry_id")
        if not base_isr.has_entry(merge_target_id):
            raise ValidationError(f"merge target {merge_target_id} not found")
    
    # Check 4: mutation sequence is correct
    if mutation.mutation_sequence_index != len(get_mutations_before(mutation)):
        raise SequenceError(f"sequence index mismatch")
    
    return True
```

**Error Handling**: 
- If validation fails, mutation is NOT applied
- User receives error message
- Mutation is not stored

### Phase 5: Localized Reconstruction

**When**: After mutation is validated and stored

**Purpose**: Recompute semantic properties only for affected entries

**Procedure**:

```python
def apply_mutation_and_reconstruct(
    mutation: SemanticMutation,
    base_isr: ResumeISR,
    current_state: DerivedSemanticState
) -> tuple[DerivedSemanticState, dict]:
    """
    Apply single mutation and reconstruct affected region.
    
    Returns:
        - Updated DerivedSemanticState
        - Performance metrics (recomputation time, entries affected)
    """
    import time
    start_time = time.time()
    
    # Step 1: Apply mutation (modify in-place, then recompute from scratch)
    new_state = deepcopy(current_state)
    new_state = apply_single_mutation(new_state, mutation)
    
    # Step 2: Recompute affected entries ONLY
    affected_entries = mutation.affected_region
    for entry_id in affected_entries:
        entry = new_state.get_entry(entry_id)
        if entry:
            # Recompute confidence, ambiguity, candidates
            entry.running_confidence = recalculate_confidence(entry, base_isr)
            entry.section_candidates = recompute_section_candidates(entry, base_isr)
            entry.ambiguity_flags = recompute_ambiguity_flags(entry, base_isr)
    
    # Step 3: Measure performance
    elapsed_ms = (time.time() - start_time) * 1000
    
    metrics = {
        "mutation_id": mutation.id,
        "mutation_type": mutation.type,
        "entries_affected": len(affected_entries),
        "recomputation_ms": elapsed_ms,
        "success": True
    }
    
    # Step 4: Verify performance constraint (I.7.1)
    if elapsed_ms > 100:
        log.warning(
            f"Mutation {mutation.id} took {elapsed_ms}ms "
            f"(expected < 100ms). Consider optimization."
        )
    
    return new_state, metrics
```

**Constraint**: 
- Recomputation must complete in < 100ms (I.7.1)
- Only affected entries recomputed
- Unaffected entries unchanged

**Guarantee**: 
- If recomputation fails, state unchanged (rollback)

### Phase 6: State Update and Return

**When**: After reconstruction succeeds

**Procedure**:

```python
def complete_mutation_application(
    mutation: SemanticMutation,
    old_state: DerivedSemanticState,
    new_state: DerivedSemanticState,
    base_isr: ResumeISR
) -> dict:
    """
    Finalize mutation application and return to UI.
    """
    # Step 1: Verify reconstruction (sanity check)
    assert new_state.applied_mutations[-1] == mutation.id
    
    # Step 2: Invalidate cache
    invalidate_semantic_state_cache()
    
    # Step 3: Log mutation event
    log_mutation_event({
        "event": "mutation_applied",
        "mutation_id": mutation.id,
        "base_isr_id": base_isr.document_id,
        "type": mutation.type,
        "sequence": mutation.mutation_sequence_index,
        "affected_count": len(mutation.affected_region),
        "timestamp": datetime.now()
    })
    
    # Step 4: Return corrected state to UI
    return {
        "status": "ok",
        "mutation_id": mutation.id,
        "corrected_state": new_state,
        "affected_entries": mutation.affected_region,
        "message": f"Corrected {mutation.type} on entry {mutation.target_entry_id}"
    }
```

---

## Mutation Replay Behavior

### Replay Definition

**Replay** is the process of deterministically reconstructing state by applying a sequence of mutations to the base ISR.

### Replay Properties

1. **Deterministic**: Same mutations → same result every time
2. **Replayable**: Can replay from any point in history
3. **Idempotent**: Applying same mutations twice is impossible (sequence index enforces)
4. **Auditable**: Can trace every change to user action

### Replay Procedure

```python
def replay_from_base(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation],
    replay_to_sequence: int | None = None
) -> DerivedSemanticState:
    """
    Replay mutations from base ISR to compute current (or historical) state.
    
    Args:
        base_isr: Parser output (immutable base)
        mutations: Complete mutation log
        replay_to_sequence: If specified, replay only up to this index
    
    Returns:
        Reconstructed semantic state
    
    Properties:
        - Deterministic
        - Can be called multiple times with same result
        - Can reconstruct historical states (by limiting replay_to_sequence)
    """
    # Step 1: Validate mutation sequence
    for i, mutation in enumerate(mutations):
        if mutation.mutation_sequence_index != i:
            raise SequenceError(f"Sequence gap at index {i}")
    
    # Step 2: Limit replay if requested
    replay_mutations = mutations
    if replay_to_sequence is not None:
        replay_mutations = mutations[:replay_to_sequence + 1]
    
    # Step 3: Start from base
    current_entries = deepcopy(base_isr.entries)
    
    # Step 4: Apply mutations in order
    for mutation in replay_mutations:
        # Mutation application is deterministic
        current_entries = apply_mutation_deterministically(
            current_entries,
            mutation,
            base_isr
        )
    
    # Step 5: Reconstruct graphs
    confidence_graph = recompute_confidence_graph(current_entries, base_isr)
    ambiguity_graph = recompute_ambiguity_graph(current_entries, base_isr)
    
    # Step 6: Return reconstructed state
    return DerivedSemanticState(
        base_isr_id=base_isr.document_id,
        applied_mutations=[m.id for m in replay_mutations],
        entries=current_entries,
        confidence_graph=confidence_graph,
        ambiguity_graph=ambiguity_graph
    )
```

### Replay Validation

```python
def validate_replay_determinism(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> bool:
    """
    Verify replay is deterministic by replaying twice and comparing.
    """
    state1 = replay_from_base(base_isr, mutations)
    state2 = replay_from_base(base_isr, mutations)
    
    if state1 != state2:
        raise DeterminismError(
            f"Replay is non-deterministic! "
            f"Two identical replays produced different states."
        )
    
    return True
```

### Historical State Reconstruction

```python
def get_state_at_mutation(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation],
    target_mutation_index: int
) -> DerivedSemanticState:
    """
    Reconstruct state as it was after a specific mutation.
    """
    return replay_from_base(
        base_isr,
        mutations,
        replay_to_sequence=target_mutation_index
    )

# Example: Get state after 5th user correction
state_after_5th_correction = get_state_at_mutation(base_isr, mutations, 4)  # 0-indexed
```

---

## Undo/Redo

### Undo: Revert Last Mutation

```python
def undo_last_mutation(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation]
) -> tuple[DerivedSemanticState, SemanticMutation]:
    """
    Revert to state before last mutation.
    """
    if not mutations:
        raise UndoError("No mutations to undo")
    
    reverted_mutation = mutations[-1]
    
    # Replay up to second-to-last mutation
    new_state = replay_from_base(base_isr, mutations[:-1])
    
    return new_state, reverted_mutation
```

### Redo: Reapply Reverted Mutation

```python
def redo_reverted_mutation(
    base_isr: ResumeISR,
    mutations: list[SemanticMutation],
    reverted_mutation: SemanticMutation
) -> DerivedSemanticState:
    """
    Reapply a mutation that was undone.
    """
    # Replay all mutations (including the reverted one)
    new_state = replay_from_base(base_isr, mutations)
    
    return new_state
```

### Undo/Redo Stack (UI-side)

```python
class UndoRedoStack:
    """Manages undo/redo in UI"""
    def __init__(self, base_isr, mutations):
        self.base_isr = base_isr
        self.all_mutations = mutations
        self.undo_stack = []  # Mutations undone
        self.redo_stack = []  # Mutations reverted
    
    def undo(self):
        if not self.all_mutations:
            return None
        
        reverted = self.all_mutations.pop()
        self.undo_stack.append(reverted)
        self.redo_stack.clear()
        
        # Replay to get new state
        new_state = replay_from_base(self.base_isr, self.all_mutations)
        return new_state
    
    def redo(self):
        if not self.undo_stack:
            return None
        
        reverted = self.undo_stack.pop()
        self.all_mutations.append(reverted)
        
        # Replay to get new state
        new_state = replay_from_base(self.base_isr, self.all_mutations)
        return new_state
```

---

## Mutation Conflict Detection

### Concurrent Mutations

If two users attempt to apply mutations simultaneously:

```python
def handle_concurrent_mutation_conflict(
    user_a_mutation: SemanticMutation,
    user_b_mutation: SemanticMutation,
    existing_mutations: list[SemanticMutation]
) -> tuple[bool, str]:
    """
    Detect and handle concurrent mutations.
    """
    # Step 1: Validate old_value for both mutations
    for mutation in [user_a_mutation, user_b_mutation]:
        retrieved = retrieve_from_base(mutation.target_entry_id, base_isr)
        if retrieved != mutation.old_value:
            # Conflict: base state changed (another user already applied mutation)
            return (False, f"Mutation {mutation.id} conflicts with existing changes")
    
    # Step 2: Check affected regions
    a_affected = set(user_a_mutation.affected_region)
    b_affected = set(user_b_mutation.affected_region)
    
    if a_affected & b_affected:  # Intersection
        # Conflict: mutations affect same entries
        return (False, f"Mutations affect same entries: {a_affected & b_affected}")
    
    # No conflict: apply first mutation
    return (True, "Mutations are independent, apply both in sequence")
```

### Prevention via Sequence Index

The sequence index prevents conflicts:

```
User A applies mutation #10
  → sequence_index=10, stored

User B attempts mutation #10 simultaneously
  → sequence_index=10, but #10 already exists
  → Sequence error, rejected
  → User B must retry with sequence_index=11
```

---

## Forbidden Mutation Patterns

### ✗ NO: In-Place Mutation of Base ISR

```python
# WRONG
mutation = SemanticMutation(...)
base_isr.entries[0].entry_type = mutation.new_value  # Modifies base!

# CORRECT
mutation = SemanticMutation(...)
mutation_log.append(mutation)
new_state = reconstruct_semantic_state(base_isr, mutation_log)
```

### ✗ NO: Destructive Mutations (Rewriting History)

```python
# WRONG
mutation_log.mutations[3].old_value = different_value  # Rewrites history!

# CORRECT
# Mutations are frozen, never modified
mutation = SemanticMutation(model_config=ConfigDict(frozen=True), ...)
```

### ✗ NO: Compacting Mutations

```python
# WRONG
# Collapse 10 mutations into 1 "batch" mutation
batch_mutation = SemanticMutation(
    type="batch",
    old_value=state_at_mutation_0,
    new_value=state_at_mutation_10
)
# Lost detail: cannot reconstruct intermediate states

# CORRECT
# Keep all 10 mutations
# Can reconstruct any intermediate state via replay
```

### ✗ NO: Merging Mutations from Different Base ISRs

```python
# WRONG
mutations_from_base_v1 = load_mutations(base_isr_v1)
mutations_from_base_v2 = load_mutations(base_isr_v2)
combined = mutations_from_base_v1 + mutations_from_base_v2
# Different bases, mutations incompatible!

# CORRECT
# Each mutation references exactly one base_isr_id
# Cannot combine mutations from different bases
```

---

## Performance Requirements

### Latency Guarantees

| Operation | Target | Maximum |
|-----------|--------|---------|
| Create mutation | 5ms | 10ms |
| Validate mutation | 10ms | 20ms |
| Apply mutation | 50ms | 100ms |
| Total correction | 65ms | 130ms |

### Monitoring

```python
def monitor_mutation_performance(mutation, elapsed_ms):
    """Track mutation performance metrics"""
    if elapsed_ms > 100:
        log.warning(f"Slow mutation: {mutation.id} took {elapsed_ms}ms")
    
    metrics_store.record({
        "mutation_type": mutation.type,
        "elapsed_ms": elapsed_ms,
        "affected_count": len(mutation.affected_region),
        "timestamp": datetime.now()
    })
```

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF mutation-runtime.md**
