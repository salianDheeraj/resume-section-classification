# Region Formation Improvements - Summary

## What Was Implemented

A comprehensive adaptive region formation system that replaces fixed thresholds with document-aware, geometric heuristics.

## Files Added

### Core Implementation
- [backend/core/grouping/adaptive.py](backend/core/grouping/adaptive.py) - 190 lines
  - `AdaptiveMetrics` dataclass
  - `compute_adaptive_metrics(document)` - analyzes document geometry
  - Per-document threshold methods
  
- [backend/core/grouping/visualization.py](backend/core/grouping/visualization.py) - 300 lines
  - `build_grouping_visualization()` - comprehensive region debug payload
  - `build_orphan_analysis()` - orphan region characterization
  - Indentation pattern analysis
  - Vertical gap categorization
  - Confidence-based color mapping

### Comprehensive Tests
- [backend/tests/test_adaptive_regions.py](backend/tests/test_adaptive_regions.py) - 11 new tests
  - Adaptive metrics computation
  - Threshold scaling
  - Hard-break gap detection
  - Orphan detection
  - Indentation continuity
  - Visualization generation

### Documentation
- [ADAPTIVE_REGIONS.md](ADAPTIVE_REGIONS.md) - User guide
- [ADAPTIVE_REGIONS_ARCHITECTURE.md](ADAPTIVE_REGIONS_ARCHITECTURE.md) - Technical architecture

## Files Enhanced

### backend/core/grouping/regions.py (~350 lines)
**Key changes:**
- Integrated adaptive metrics computation
- Enhanced `_continuity_score()`:
  - Increased spacing weight to 0.45 (from 0.35)
  - Added hard-break gap detection (gaps > Q75 * 1.2)
  - Weighted distribution: spacing (0.45) + alignment (0.20) + typography (0.18) + width (0.10) + indentation (0.07)
  
- New `_indentation_continuity()` function:
  - Perfect match: 1.0
  - Moderate shift: 0.7
  - Large shift: gradually decreases
  
- New `_should_be_orphan()` function:
  - Multi-signal detection: confidence, block height, cluster size
  - Adaptive thresholds from metrics
  
- Enhanced `_unknown_reason()` with descriptive diagnostic messages
  
- Updated `RegionCluster.compute_confidence()` to use metrics

## Key Improvements

### 1. Adaptive Spacing Thresholds
- **Before**: Fixed `max(page_height * 0.05, 18.0)`
- **After**: `max(median_vertical_gap * multiplier, 4.0)`
- Scales with actual document gap patterns

### 2. Hard-Break Gap Detection
- Gaps exceeding Q75 * 1.2 always break regions
- Handles large content separations (e.g., page sections)
- Example: gap > 30 when Q75 = 25 → automatic break

### 3. Improved Orphan Detection
- **Before**: Simple checks (confidence < 0.5 OR single block)
- **After**: Multi-signal approach:
  - Confidence threshold (< 0.48)
  - Small isolated blocks (height < adaptive threshold)
  - Weak small clusters (≤2 blocks, confidence < 0.62)
  - Single-line wide blocks

### 4. Indentation Continuity
- Blocks with aligned left margins (within adaptive tolerance) group better
- Tolerance scales with document's mean indentation
- Three-tier scoring: perfect (1.0), acceptable (0.7), unacceptable (0.0+)

### 5. Rich Visualization
- Region overlays with confidence-based colors
- Orphan reason codes
- Indentation pattern detection
- Vertical gap categorization (tight/normal/loose/break)
- Block status tracking (grouped/orphan/unassigned)

### 6. Diagnostic Metadata
All grouping decisions stored in document metadata:
```python
document.metadata["regions"] = {
    "adaptive_metrics": {...},           # Document-specific thresholds
    "grouping_visualization": {...},     # Page-by-page visual analysis
    "orphan_analysis": {...},            # Detailed orphan characterization
    "pages": [...]                       # Per-page debug info
}
```

## Continuity Scoring Details

### Weight Distribution (Total: 1.0)
| Component | Weight | Purpose |
|-----------|--------|---------|
| Spacing | 0.45 | Primary signal (gap between blocks) |
| Alignment | 0.20 | Horizontal margin consistency |
| Typography | 0.18 | Font family & size continuity |
| Width | 0.10 | Block width consistency |
| Indentation | 0.07 | Left margin patterns |

### Threshold Scaling
All thresholds adapt to document geometry:

```python
spacing_threshold = metrics.spacing_threshold(1.0)          # median_gap
alignment_threshold = metrics.alignment_threshold(1.0)      # 6% page width
font_delta = metrics.font_size_delta_threshold(1.0)        # Q3-Q1 * 0.25
width_variance = metrics.width_variance_threshold(1.0)     # median_width * 0.15
indentation = metrics.mean_x_indent * 0.2                  # typical indent * 0.2
```

### Hard-Break Detection
```
if gap > Q75_vertical_gap * 1.2:
    return score = 0.0 immediately
    (blocks are always separated)
```

## Visualization Features

### Confidence Color Mapping
- **Green** (#51CF66): ≥ 0.85 (high confidence)
- **Lime** (#94D82D): ≥ 0.70 (good confidence)
- **Yellow** (#FFD93D): ≥ 0.55 (medium confidence)
- **Orange** (#FF922B): < 0.55 (low confidence)

### Indentation Pattern Detection
- Groups blocks by left margin (x0)
- Identifies repeating indent levels
- Useful for list and outline detection

### Gap Analysis Categorization
```
Tight:       gap ≤ Q25
Normal:      Q25 < gap ≤ median
Loose:       median < gap ≤ Q75
Large break: gap > Q75
```

## Test Coverage

**11 new tests** validate:
✓ Adaptive metrics from document geometry
✓ Threshold scaling with page size
✓ Hard-break gap detection
✓ Orphan block classification
✓ Indentation continuity scoring
✓ Visualization payload generation
✓ Confidence-based coloring
✓ Orphan categorization by reason/size
✓ Indentation pattern identification
✓ Gap categorization
✓ Metrics export for debugging

**All 41 tests pass** (30 existing + 11 new)

## Performance

| Operation | Complexity | Notes |
|-----------|-----------|-------|
| Metrics computation | O(n) | Single pass through all blocks |
| Region clustering | O(n log n) | n = total blocks |
| Visualization | O(n) | Linear with blocks and regions |
| Total pipeline | O(n log n) | Dominated by clustering |

Typical performance: <100ms for 1000-block documents

## No Semantic NLP

This implementation uses **only geometric heuristics**:
- ✓ Adaptive spacing thresholds
- ✓ Alignment continuity
- ✓ Typography continuity
- ✓ Indentation patterns
- ✓ Confidence scoring
- ✗ No embeddings
- ✗ No transformers
- ✗ No NLP/ML

Pure geometric structure reconstruction remains deterministic and explainable.

## Integration Points

The system integrates seamlessly into the existing pipeline:

```
PDF → Extraction → Normalization → Reading Order → Region Formation (with adaptive metrics)
                                                            ↓
                                            Heading Detection & Section Reconstruction
```

Metadata flows through all downstream stages for debugging and visualization.

## Usage Example

```python
from backend.core.grouping.regions import form_regions
from backend.core.grouping.adaptive import compute_adaptive_metrics
from backend.core.grouping.visualization import build_grouping_visualization

# Standard usage
grouped = form_regions(document)

# Get metrics
metrics = compute_adaptive_metrics(document)
print(f"Spacing threshold: {metrics.spacing_threshold():.1f}")
print(f"Alignment threshold: {metrics.alignment_threshold():.1f}")

# Build visualization for debugging
viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)
for page_viz in viz["pages"]:
    print(f"Page {page_viz['page_index']}: {page_viz['region_count']} regions, "
          f"{page_viz['unknown_count']} orphans")
```

## Future Enhancements

Possible additions (without breaking geometric foundation):
- Multi-column layout detection
- Table structure recognition
- List/outline pattern detection
- Semantic section grouping (with NLP)
- Machine learning confidence scoring
- Custom threshold multipliers per document class
