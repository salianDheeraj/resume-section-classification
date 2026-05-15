# Adaptive Region Formation System

## Overview

The enhanced region formation system uses adaptive, document-aware heuristics instead of fixed thresholds to detect and group text blocks into meaningful regions. This approach is more robust across documents with varying geometry and typography.

## Key Improvements

### 1. Adaptive Metrics (`backend/core/grouping/adaptive.py`)

Instead of fixed thresholds, the system computes per-document metrics:

```python
metrics = compute_adaptive_metrics(document)
```

Computed metrics include:
- **Vertical spacing**: `median_vertical_gap`, `q25_vertical_gap`, `q75_vertical_gap`
- **Typography**: `median_font_size`, `q75_font_size`, `q25_font_size`
- **Block geometry**: `median_block_width`, `median_line_height`
- **Indentation**: `mean_x_indent`
- **Orphan threshold**: `orphan_block_height_threshold`

All thresholds scale relative to the document's actual geometry:

```python
spacing_threshold = metrics.spacing_threshold(multiplier=1.0)
alignment_threshold = metrics.alignment_threshold(multiplier=1.0)
font_delta_threshold = metrics.font_size_delta_threshold(multiplier=1.0)
width_variance_threshold = metrics.width_variance_threshold(multiplier=1.0)
```

### 2. Enhanced Continuity Scoring

Block continuity is evaluated across five dimensions with weighted importance:

#### Spacing Score (Weight: 0.45)
- Dominant signal: large gaps break regions
- Hard-break detection: gaps > Q75 * 1.2 return 0.0
- Adaptive threshold: scaled by document's median gap

#### Alignment Score (Weight: 0.20)
- Horizontal alignment relative to adaptive threshold
- Tolerance scales with page width

#### Typography Score (Weight: 0.18)
- Font family matching (60% weight)
- Font size continuity (40% weight)
- Adaptive size delta threshold

#### Width Score (Weight: 0.10)
- Block width consistency
- Adaptive tolerance

#### Indentation Score (Weight: 0.07)
- Left margin consistency
- Three-tier scoring: perfect match (1.0), moderate shift (0.7), large shift (0.0+)

```python
score = (
    0.45 * spacing_score +
    0.20 * alignment_score +
    0.18 * typography_score +
    0.10 * width_score +
    0.07 * indentation_score
)
```

### 3. Improved Orphan Detection

Blocks are classified as orphan/unknown regions using multiple signals:

```python
def _should_be_orphan(cluster, metrics, confidence):
    # Signal 1: Low confidence threshold
    if confidence < 0.48:
        return True
    
    # Signal 2: Small isolated blocks
    if len(cluster.blocks) == 1:
        block = cluster.blocks[0]
        if block.bbox.height < metrics.orphan_block_height_threshold:
            return True
        if len(block.lines) <= 1:
            return True
    
    # Signal 3: Weak small clusters
    if len(cluster.blocks) <= 2 and confidence < 0.62:
        return True
    
    return False
```

### 4. Indentation Continuity

Blocks with similar left indentation are more likely to belong together:

```python
def _indentation_continuity(previous, current, metrics):
    indent_delta = abs(current.bbox.x0 - previous.bbox.x0)
    indent_threshold = max(metrics.mean_x_indent * 0.2, 8.0)
    
    if indent_delta <= indent_threshold:
        return 1.0              # Perfect alignment
    elif indent_delta <= indent_threshold * 2:
        return 0.7              # Acceptable shift
    else:
        return 0.0 + penalty    # Large shift (penalized)
```

### 5. Visualization Tools (`backend/core/grouping/visualization.py`)

#### Comprehensive Grouping Visualization

```python
viz = build_grouping_visualization(document, metrics, regions, unknown_regions)
```

Includes per-page analysis:
- **Region overlays**: confidence scores with color mapping
- **Unknown region overlays**: reason codes and block counts
- **Block status**: orphan, grouped, or unassigned
- **Indentation patterns**: identified continuity patterns
- **Gap analysis**: categorization and statistics

#### Orphan Region Analysis

```python
orphan_analysis = build_orphan_analysis(unknown_regions, document)
```

Provides:
- Count by reason: "isolated block", "weak cluster", etc.
- Distribution by page
- Categorization by size: small, medium, large
- Block details for debugging

#### Confidence-based Coloring

```python
color = _confidence_color(confidence)
# >= 0.85: Green   (#51CF66)
# >= 0.70: Lime    (#94D82D)
# >= 0.55: Yellow  (#FFD93D)
# < 0.55:  Orange  (#FF922B)
```

## Usage

### Basic Region Formation

```python
from backend.core.grouping.regions import form_regions
from backend.core.grouping.adaptive import compute_adaptive_metrics

document = extract_pdf(pdf_path)
grouped = form_regions(document)
metrics = compute_adaptive_metrics(document)

print(f"Regions: {len(grouped.regions)}")
print(f"Orphans: {len(grouped.unknown_regions)}")
print(f"Metrics: {metrics.to_dict()}")
```

### Visualization

```python
from backend.core.grouping.visualization import build_grouping_visualization

viz = build_grouping_visualization(grouped, metrics, grouped.regions, grouped.unknown_regions)

# Access per-page visualization
for page_viz in viz["pages"]:
    print(f"Page {page_viz['page_index']}: {page_viz['region_count']} regions")
    for region in page_viz["regions"]:
        print(f"  Region confidence: {region['confidence']:.2f}")
```

### Orphan Analysis

```python
from backend.core.grouping.visualization import build_orphan_analysis

orphan_analysis = build_orphan_analysis(grouped.unknown_regions, grouped)

print(f"Total orphans: {orphan_analysis['total_orphans']}")
print(f"By reason: {orphan_analysis['by_reason']}")
print(f"By size: {orphan_analysis['by_size']}")
```

## Adaptive Threshold Multipliers

Thresholds can be adjusted using multipliers for different use cases:

```python
# Tighter grouping (fewer orphans)
spacing_threshold = metrics.spacing_threshold(multiplier=1.3)
alignment_threshold = metrics.alignment_threshold(multiplier=1.5)

# Stricter grouping (more orphans)
spacing_threshold = metrics.spacing_threshold(multiplier=0.7)
alignment_threshold = metrics.alignment_threshold(multiplier=0.5)
```

## Stored Metadata

Region metadata includes rich debugging information:

```python
document.metadata["regions"] = {
    "created_at": "2026-05-09T12:00:00.000000+00:00",
    "region_count": 5,
    "unknown_region_count": 2,
    "adaptive_metrics": {
        "median_line_height": 14.5,
        "median_vertical_gap": 8.2,
        "median_block_width": 450.3,
        "q75_vertical_gap": 25.1,
        "q25_vertical_gap": 3.2,
        "mean_x_indent": 22.5,
        "median_font_size": 11.0,
        "q75_font_size": 12.0,
        "q25_font_size": 10.0,
        "page_width": 612.0,
        "page_height": 792.0,
        "orphan_block_height_threshold": 11.6
    },
    "grouping_visualization": {...},
    "orphan_analysis": {...},
    "pages": [...]
}
```

## Key Design Principles

1. **No Fixed Thresholds**: All thresholds derive from document geometry
2. **Spacing is Primary**: Vertical gaps are the dominant grouping signal
3. **Hard-Break Detection**: Large outlier gaps always break regions
4. **Explicit Orphans**: Unknown regions carry descriptive reasons
5. **Visible Confidence**: All grouping decisions include confidence scores
6. **Deterministic**: Same document produces identical results
7. **Debuggable**: Complete visualization and metadata for analysis

## Testing

Run adaptive region tests:

```bash
pytest backend/tests/test_adaptive_regions.py -v
```

Tests cover:
- Adaptive metrics computation
- Threshold scaling
- Hard-break gap detection
- Orphan detection
- Indentation continuity
- Visualization payload generation
- Confidence-based categorization

## Performance

- Metrics computation: O(n) where n = total blocks
- Region clustering: O(m log m) where m = ordered blocks per page
- Visualization: O(total_blocks + total_regions)

No ML or NLP required - purely geometric analysis.
