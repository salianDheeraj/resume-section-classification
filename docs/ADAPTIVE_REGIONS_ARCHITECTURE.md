# Region Formation Improvements - Architecture

## Module Organization

### New Modules

1. **`backend/core/grouping/adaptive.py`** (190 lines)
   - Per-document adaptive metric computation
   - Threshold calculation methods
   - Sampling functions for geometry analysis
   - `AdaptiveMetrics` dataclass

2. **`backend/core/grouping/visualization.py`** (300 lines)
   - Grouping decision visualization
   - Confidence-based color mapping
   - Orphan region analysis
   - Indentation and gap analysis
   - Layout debugging tools

### Enhanced Modules

1. **`backend/core/grouping/regions.py`** (~350 lines)
   - Replaced fixed thresholds with adaptive metrics
   - Enhanced `_continuity_score()` with hard-break detection
   - New `_indentation_continuity()` function
   - Improved `_should_be_orphan()` with multi-signal detection
   - Better `_unknown_reason()` with adaptive context
   - Updated `RegionCluster.compute_confidence()` to use metrics

## Data Flow

```
PDF Document
    ↓
Extraction → Normalization → Reading Order
    ↓
compute_adaptive_metrics(document)
    ├→ median_vertical_gap
    ├→ median_font_size
    ├→ median_block_width
    ├→ mean_x_indent
    ├→ orphan_block_height_threshold
    └→ Q75/Q25 percentiles
    ↓
_cluster_blocks(document, metrics)
    ├→ For each page:
    │   ├→ Order blocks by reading order
    │   └→ Group consecutive blocks if continuity_score >= 0.56
    ↓
_continuity_score(block1, block2, metrics)
    ├→ Vertical spacing check (hard-break if gap > Q75 * 1.2)
    ├→ Alignment score (adaptive threshold)
    ├→ Typography score (adaptive font delta)
    ├→ Width score (adaptive variance)
    ├→ Indentation score (adaptive indent delta)
    └→ Weighted average (0.45 + 0.20 + 0.18 + 0.10 + 0.07 = 1.0)
    ↓
_finalize_cluster(cluster, metrics)
    ├→ Compute cluster confidence
    ├→ Determine if orphan via _should_be_orphan()
    └→ Create Region or UnknownRegion
    ↓
build_grouping_visualization(document, metrics, regions, unknowns)
    ├→ Per-page visualization
    ├→ Region overlays with confidence colors
    ├→ Indentation patterns
    └→ Gap analysis
    ↓
Grouped Document with Rich Metadata
```

## Continuity Scoring Breakdown

### Example Calculation

Given:
- Block 1: font=Helvetica, size=11, x0=20, width=130, y1=88
- Block 2: font=Helvetica, size=11, x0=20, width=130, y0=100
- Gap: 12
- Page width: 600

Metrics:
- median_vertical_gap: 6
- spacing_threshold: 6
- alignment_threshold: 36

Scores:
- spacing_score = 1 - min(12/6, 1) = 1 - 1 = 0.0
- alignment_score = 1 - min(0/36, 1) = 1 - 0 = 1.0
- typography_score = 1 - min(0/5, 1) = 1.0
- width_score = 1 - min(0/78, 1) = 1.0
- indentation_score = 1.0 (same x0)

Final score = 0.45*0 + 0.20*1 + 0.18*1 + 0.10*1 + 0.07*1 = 0.55

Result: Below threshold (0.56) → Different clusters

### Hard-Break Detection

If gap > Q75 * 1.2:
- Return immediately with score = 0.0
- Reason: "hard_break_gap={gap}"

Example:
- Q75: 25
- Hard-break threshold: 30
- Gap: 150 > 30 → Score = 0.0

## Orphan Detection Multi-Signal Approach

```
Decision Tree:

confidence < 0.48?
├→ YES → ORPHAN
└→ NO
    ├→ len(blocks) == 1?
    │   ├→ YES
    │   │   ├→ height < orphan_threshold? → ORPHAN
    │   │   ├→ single_line & wide? → ORPHAN
    │   │   └→ NO → REGION
    │   └→ NO
    │       ├→ len(blocks) <= 2 & confidence < 0.62? → ORPHAN
    │       └→ NO → REGION
```

## Visualization Architecture

### Page-Level Visualization

```python
page_viz = {
    "page_index": 0,
    "region_count": 5,
    "regions": [
        {
            "type": "region",
            "region_id": "region_p0000_r0000",
            "bbox": {...},
            "confidence": 0.85,
            "block_count": 3,
            "color": "#51CF66",  # Green
            "label": "Region r0000 (0.85)"
        }
    ],
    "unknowns": [
        {
            "type": "unknown",
            "region_id": "unknown_p0000_u0001",
            "bbox": {...},
            "block_count": 1,
            "reason": "isolated block with weak spatial continuity",
            "color": "#FF6B6B",  # Red
            "label": "Orphan u0001"
        }
    ],
    "blocks": [
        {
            "block_id": "block_xxx",
            "bbox": {...},
            "status": "grouped",  # or "orphan" or "unassigned"
            "color": "#51CF66"
        }
    ],
    "indentation_patterns": {...},
    "gaps_analysis": {...}
}
```

### Confidence Color Mapping

| Range     | Color  | Hex     | Meaning |
|-----------|--------|---------|---------|
| ≥ 0.85    | Green  | #51CF66 | High confidence |
| ≥ 0.70    | Lime   | #94D82D | Good confidence |
| ≥ 0.55    | Yellow | #FFD93D | Medium confidence |
| < 0.55    | Orange | #FF922B | Low confidence |

## Integration Points

### Region Formation Pipeline

```
form_regions(document, store=None)
    1. Compute adaptive metrics
    2. Build block lookup
    3. Cluster blocks using continuity scores
    4. Finalize clusters → regions + unknowns
    5. Build visualization
    6. Build orphan analysis
    7. Store metadata
    8. Persist artifacts (if store provided)
```

### Metadata Storage

```python
document.metadata["regions"] = {
    "adaptive_metrics": AdaptiveMetrics.to_dict(),
    "grouping_visualization": build_grouping_visualization(...),
    "orphan_analysis": build_orphan_analysis(...),
    "pages": [...]
}
```

## Performance Characteristics

| Operation | Complexity | Notes |
|-----------|-----------|-------|
| Metrics computation | O(n) | Single pass through all blocks |
| Percentile calculation | O(m log m) | m = sample size, usually small |
| Block clustering | O(p * m log m) | p = pages, m = blocks per page |
| Visualization | O(n + r) | n = blocks, r = regions |
| Orphan analysis | O(u) | u = unknown regions |

Total: **O(n log n)** where n = total blocks

## Future Enhancements

1. **Semantic Continuity**: Could add NLP to detect content-level coherence
2. **Machine Learning**: Could train confidence scoring if labeled data available
3. **Column Detection**: Could identify multi-column layouts
4. **Table Recognition**: Could detect tabular structures
5. **List Handling**: Could recognize bullet/number list patterns

All of these would be add-ons on top of the current geometric foundation.
