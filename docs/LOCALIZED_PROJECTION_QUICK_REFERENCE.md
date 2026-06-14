# Quick Reference: Bounded Localized Projection Refinement

## What Is It?

A runtime enhancement that detects local column structure in Y-bounded bands to improve continuation containment in complex resume layouts.

**In one sentence**: When global projection misses nested columns, localized refinement finds them.

## When Is It Used?

Automatically, during `ContainmentRuntimeContext` initialization:

```python
# No explicit API needed - it's automatic!
context = ContainmentRuntimeContext(spans, document)
# → LocalizedProjectionRefiner.refine_document() runs automatically
# → Localized valleys are computed
# → Continuation penalties use them automatically
```

## What Gets Created?

### LocalizedValley (Ephemeral)
- Represents local whitespace gaps
- Bounded to single Y-band (not recursive)
- Applied as probabilistic resistance (not hard rule)
- Runtime-only, never saved to ISR

### LocalizedBand (Internal)
- Temporary Y-bounded region for analysis
- Generated from major global Y-valleys
- Single-level only (no recursion)

## Key APIs

### Main Entry Point

```python
from backend.semantic.containment import LocalizedProjectionRefiner

# Standalone usage (if needed)
localized_valleys = LocalizedProjectionRefiner.refine_document(
    spans=evidence_spans,
    global_y_valleys={page_idx: [Valley, ...]},
    global_x_valleys={page_idx: [Valley, ...]}
)
# Returns: Dict[int, List[LocalizedValley]]
```

### Penalty Calculation

```python
from backend.semantic.containment import ContainmentPenaltyEngine

penalty = ContainmentPenaltyEngine.localized_valley_penalty(
    span_a=span_a,
    span_b=span_b,
    localized_valleys=[LocalizedValley, ...]
)
# Returns: float (0.0 to 0.60)
# No penalty if valley not in active zone
```

### Data Access (Runtime Context)

```python
context = ContainmentRuntimeContext(spans, document)

# Access localized valleys by page
for page_idx, valleys in context.localized_valleys.items():
    for valley in valleys:
        print(f"Valley: {valley.valley_id}")
        print(f"  X-range: {valley.x0:.1f} - {valley.x1:.1f} pt")
        print(f"  Y-band: {valley.y0:.1f} - {valley.y1:.1f} pt")
        print(f"  Confidence: {valley.confidence:.2f}")
```

## Configuration

**No configuration needed.** All thresholds are hardcoded for optimal resume layout handling:

| Parameter | Value | Purpose |
|-----------|-------|---------|
| Major valley width | > 15pt | Minimum Y-valley to trigger band |
| Major valley severity | > 0.5 | Confidence threshold |
| Local threshold | 0.10 × avg | Valley detection sensitivity |
| Minimum local width | 2pt | Smallest detectable column gap |
| Penalty per valley | 0.25 max | Probabilistic resistance |
| Total penalty cap | 0.60 | Hard ceiling per page |

## Debugging

### View Overlays

In the frontend, localized valleys appear as:
- **Kind**: `localized-x-valley`
- **Color**: Distinct shade (configurable by frontend)
- **Tooltip**: Shows valley range and confidence
- **Metadata**: Includes parent band ID and local context flag

### Inspect at Runtime

```python
# In continuation logic or tests
context = ContainmentRuntimeContext(spans, document)
for page_idx, valleys in context.localized_valleys.items():
    print(f"Page {page_idx}: {len(valleys)} local valleys")
    for v in valleys:
        print(f"  {v.valley_id}: x={v.x0:.1f}-{v.x1:.1f}, "
              f"y={v.y0:.1f}-{v.y1:.1f}, conf={v.confidence:.2f}")
```

### Check Penalty Application

```python
# In continuation logic
penalty = context.get_transition_penalty(span_a, span_b)
if penalty > 0:
    print(f"Penalty {penalty:.3f} applied (includes {len(localized_valleys)} local valleys)")
```

## Testing

Run the comprehensive test suite:

```bash
source .venv/bin/activate
python -m pytest backend/semantic/containment/tests/test_localized_projection.py -v
```

Expected: **15/15 tests passing**

## Important Guarantees

✅ **No Recursion**: Single refinement pass, depth=1 enforced  
✅ **No Persistence**: Ephemeral data, never saved  
✅ **No Topology**: No graph structures, no ownership models  
✅ **No ISR Contamination**: Purely runtime metadata  
✅ **Probabilistic**: Reduces score, doesn't block transitions  
✅ **Backward Compatible**: Global projection unchanged  

## Common Scenarios

### Scenario 1: Two-Column Resume
```
[Title     Date]  ← Global projection misses this
[Content] [Skills]

Local refinement detects:
- Y-band between header and body
- X-valley between columns
- Applies penalty when crossing columns
```

### Scenario 2: Nested Bullet Lists
```
Job Title
- Item 1
  - Nested 1  ← Different indentation
  - Nested 2

Local refinement detects:
- Y-band around nested list
- Local indentation valleys
- Preserves list structure
```

### Scenario 3: Sidebar Layout
```
[Main Content] [Dates]
              [Location]

Local refinement detects:
- Y-band for section
- X-valley between main and sidebar
- Allows continuation within main, penalizes cross-column
```

## Troubleshooting

### Problem: Too many local valleys detected

**Check**: Y-valley thresholds in `_generate_bands()`
- Increase `v.width > 15.0` threshold
- Increase `v.severity > 0.5` threshold

### Problem: Penalties too weak

**Check**: `localized_valley_penalty()` method
- Increase multiplier from 0.25 to 0.30-0.35
- Decrease cap from 0.60 to 0.40-0.50

### Problem: No local valleys detected

**Likely**: Page has no major Y-valleys
- No large vertical gaps
- Text is uniformly distributed
- This is expected and correct

### Problem: Performance degradation

**Check**: Band span collection in `_collect_band_spans()`
- Should be O(n) for n spans
- If slow, verify overlap calculation is correct

## Integration Notes

### Continuation Reconstruction
- **Already integrated**: Penalties automatically applied
- **No code changes needed**: Uses ContainmentRuntimeContext.get_transition_penalty()

### Penalty Engine
- **Already integrated**: Called from calculate_transition_penalty()
- **No code changes needed**: Penalties summed with global penalties

### Projection Overlays
- **Already integrated**: Automatic overlay generation
- **Frontend sees**: localized-x-valley overlays same as global valleys

## References

- **Full Docs**: `docs/BOUNDED_LOCALIZED_PROJECTION.md`
- **Implementation**: `backend/semantic/containment/localized_projection.py`
- **Tests**: `backend/semantic/containment/tests/test_localized_projection.py`
- **Data Models**: `backend/semantic/containment/containment_models.py`
- **Integration Points**: `containment_runtime.py`, `containment_penalties.py`, `stage.py`

## Version History

| Version | Date | Status |
|---------|------|--------|
| 1.0 | 2026-05-27 | Complete, tested, integrated |

---

**Bottom Line**: It works automatically. Inspect via overlays. Don't configure. Results in continuation logic. ✅
