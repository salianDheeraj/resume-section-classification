# Confidence Graph and Signal Provenance

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all confidence calculations  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the confidence system: how confidence values are computed, attributed to specific signals, and made explainable to users and auditors.

Every confidence score must be traceable to explicit, named signal sources (Invariant I.5.1, I.5.2). No black-box confidence or hidden aggregation.

---

## Core Confidence Model

### ConfidenceSignal (Named Signal Source)

A signal is a measured observation that contributes to confidence. Every signal must have:

```python
@dataclass
class ConfidenceSignal:
    """Named signal with explicit source and measurement method"""
    
    name: str                               # e.g., "typography_alignment"
    description: str                        # Human-readable
    measurement_method: str                 # How calculated
    value: float                            # 0.0-1.0
    source: str                             # What data type measured (span, bbox, etc.)
    
    # Signal reliability
    signal_reliability: float               # 0.0-1.0 (confidence in signal itself)
    
    # Thresholds
    threshold: float | None                 # Threshold for "passing"
    passes_threshold: bool                  # Did signal exceed threshold?
    
    # Explanation
    reasoning: str                          # Plain text rationale
    sample_data: dict                       # Concrete values (for UI tooltip)
```

### ConfidenceEdge (Complete Confidence Value)

An edge is a confidence value with complete signal provenance:

```python
@dataclass
class ConfidenceEdge:
    """Complete confidence with signal breakdown"""
    
    entity_id: UUID                         # What entity (entry, section)
    entity_type: str                        # "entry", "section"
    
    # Confidence value
    final_value: float                      # 0.0-1.0 (final score)
    
    # Component signals (complete breakdown)
    signals: dict[str, ConfidenceSignal]    # name → signal details
    
    # Aggregation
    formula: str                            # How signals combined
    aggregation_method: str                 # "weighted_average", "min", "threshold"
    weights: dict[str, float]               # Per-signal weights
    
    # Threshold
    threshold: float                        # Threshold for decision
    passes_threshold: bool                  # Did final_value > threshold?
    
    # Explanation
    reasoning: str                          # Complete explanation
    
    # Metadata
    computed_at: datetime
    signal_count: int
    passing_signal_count: int
```

### Confidence Graph

The confidence graph is a complete record of all confidence values for all entities:

```python
@dataclass
class ConfidenceGraph:
    """Complete confidence tracking for all entities"""
    
    document_id: str
    computed_at: datetime
    
    # Edges: entity_id → confidence value
    edges: dict[UUID, ConfidenceEdge]       # Per-entity confidence
    
    # Statistics
    mean_confidence: float
    median_confidence: float
    low_confidence_count: int               # < 0.60
    high_confidence_count: int              # >= 0.80
    ambiguous_count: int                    # Flag multiple valid interpretations
```

---

## Standard Signals

### Entry-Level Signals

| Signal | Measures | Range | Source |
|--------|----------|-------|--------|
| `typography_alignment` | Font size/weight consistency | 0.0-1.0 | FontAnalyzer |
| `spacing_continuity` | Gap uniformity | 0.0-1.0 | SpacingProfiler |
| `content_coherence` | Semantic similarity | 0.0-1.0 | ContentAnalyzer |
| `visual_containment` | Geometric grouping | 0.0-1.0 | ContainmentAnalyzer |
| `reading_order_sequence` | Top-to-bottom order | 0.0-1.0 | ReadingOrderValidator |
| `role_entity_presence` | Job/degree/org detection | 0.0-1.0 | EntityExtractor |
| `date_field_presence` | Date range present | 0.0-1.0 | DateExtractor |
| `context_awareness` | Matches surrounding entries | 0.0-1.0 | ContextAnalyzer |
| `micro_boundary_fit` | Continuation momentum decay | 0.0-1.0 | MicroBoundaryLayer |

### Measurement Methods

#### typography_alignment Signal

```python
def measure_typography_alignment(spans: list[EvidenceSpan]) -> ConfidenceSignal:
    """Measure font consistency across spans"""
    if len(spans) < 2:
        return ConfidenceSignal(
            name="typography_alignment",
            value=1.0,  # Single span is trivially aligned
            reasoning="Only one span, trivially aligned"
        )
    
    # Extract font sizes
    font_sizes = [s.provenance.get("font_size") for s in spans]
    font_sizes = [f for f in font_sizes if f is not None]
    
    if not font_sizes:
        return ConfidenceSignal(
            name="typography_alignment",
            value=0.5,
            reasoning="Font size unavailable"
        )
    
    # Calculate coefficient of variation
    mean_size = np.mean(font_sizes)
    std_dev = np.std(font_sizes)
    coeff_var = std_dev / mean_size if mean_size > 0 else 1.0
    
    # Convert to 0-1 range (lower coeff_var = higher confidence)
    # coeff_var 0.0 → confidence 1.0
    # coeff_var 0.5 → confidence 0.0
    confidence = max(0.0, 1.0 - (coeff_var / 0.5))
    
    return ConfidenceSignal(
        name="typography_alignment",
        description="Font sizes consistent",
        measurement_method="coefficient_of_variation(font_sizes)",
        value=confidence,
        source="span.provenance['font_size']",
        signal_reliability=0.8,  # Font metadata sometimes missing
        threshold=0.50,
        passes_threshold=confidence > 0.50,
        reasoning=(
            f"Font sizes: {font_sizes}. "
            f"Coefficient of variation: {coeff_var:.2f}. "
            f"Confidence: {confidence:.2f}."
        ),
        sample_data={
            "font_sizes": font_sizes,
            "mean": mean_size,
            "std_dev": std_dev,
            "coeff_var": coeff_var
        }
    )
```

#### spacing_continuity Signal

```python
def measure_spacing_continuity(spans: list[EvidenceSpan]) -> ConfidenceSignal:
    """Measure gap uniformity between spans"""
    if len(spans) < 2:
        return ConfidenceSignal(
            name="spacing_continuity",
            value=1.0,
            reasoning="Only one span, trivially continuous"
        )
    
    # Calculate gaps between consecutive spans
    gaps = []
    for i in range(len(spans) - 1):
        gap = spans[i + 1].bbox.y0 - spans[i].bbox.y1
        gaps.append(gap)
    
    # Profile gaps (using LocalLineSpacingProfile)
    profile = LocalLineSpacingProfile(spans)
    spacing_rhythm = profile.calculate_spacing_rhythm()
    
    # Confidence based on rhythm stability
    rhythm_stability = 1.0 - spacing_rhythm.coefficient_of_variation
    
    return ConfidenceSignal(
        name="spacing_continuity",
        description="Gaps between spans uniform",
        measurement_method="LocalLineSpacingProfile.spacing_rhythm_stability",
        value=rhythm_stability,
        source="span.bbox.y0, span.bbox.y1",
        signal_reliability=0.9,
        threshold=0.60,
        passes_threshold=rhythm_stability > 0.60,
        reasoning=(
            f"Gaps (pixels): {gaps}. "
            f"Rhythm stability: {rhythm_stability:.2f}."
        ),
        sample_data={
            "gaps": gaps,
            "mean_gap": np.mean(gaps),
            "gap_std_dev": np.std(gaps),
            "spacing_rhythm": spacing_rhythm.rhythm_profile
        }
    )
```

#### content_coherence Signal

```python
def measure_content_coherence(spans: list[EvidenceSpan]) -> ConfidenceSignal:
    """Measure semantic similarity within span sequence"""
    if len(spans) < 2:
        return ConfidenceSignal(
            name="content_coherence",
            value=1.0,
            reasoning="Only one span, trivially coherent"
        )
    
    # Analyze semantic relationships
    text_contents = [s.text for s in spans]
    
    # Check for role keywords (title, org, date)
    has_title = any(detect_title(text) for text in text_contents)
    has_org = any(detect_organization(text) for text in text_contents)
    has_date = any(detect_date(text) for text in text_contents)
    
    # Calculate coherence
    coherence_components = [has_title, has_org, has_date]
    coherence = np.mean(coherence_components)
    
    return ConfidenceSignal(
        name="content_coherence",
        description="Semantic role fields present",
        measurement_method="role_field_detection",
        value=coherence,
        source="span.text",
        signal_reliability=0.7,  # Text parsing can be ambiguous
        threshold=0.50,
        passes_threshold=coherence > 0.50,
        reasoning=(
            f"Has title: {has_title}, "
            f"has org: {has_org}, "
            f"has date: {has_date}. "
            f"Coherence: {coherence:.2f}."
        ),
        sample_data={
            "text_contents": text_contents,
            "has_title": has_title,
            "has_org": has_org,
            "has_date": has_date
        }
    )
```

#### visual_containment Signal

```python
def measure_visual_containment(spans: list[EvidenceSpan]) -> ConfidenceSignal:
    """Measure geometric grouping (no visual boundaries crossed)"""
    # Use ContainmentRuntimeContext to analyze visual grouping
    containment = ContainmentRuntimeContext(spans)
    
    # Check if spans cross any visual valleys (gaps)
    valleys = containment.get_y_valleys(page=spans[0].page)
    
    crosses_valley = False
    for valley_y in valleys:
        for span in spans:
            if span.bbox.y0 <= valley_y <= span.bbox.y1:
                crosses_valley = True
                break
    
    containment_confidence = 1.0 if not crosses_valley else 0.5
    
    return ConfidenceSignal(
        name="visual_containment",
        description="Spans not separated by visual boundary",
        measurement_method="containment_valley_crossing_check",
        value=containment_confidence,
        source="span.bbox, ContainmentRuntimeContext.valleys",
        signal_reliability=0.8,
        threshold=0.50,
        passes_threshold=containment_confidence > 0.50,
        reasoning=(
            f"Detected {len(valleys)} visual valleys. "
            f"Crosses valley: {crosses_valley}. "
            f"Containment confidence: {containment_confidence:.2f}."
        ),
        sample_data={
            "valley_count": len(valleys),
            "valley_positions": valleys,
            "crosses_valley": crosses_valley
        }
    )
```

---

## Confidence Aggregation Formulas

### Entry Confidence (Weighted Average)

```python
def calculate_entry_confidence(
    spans: list[EvidenceSpan],
    base_isr: ResumeISR
) -> ConfidenceEdge:
    """
    Calculate entry confidence from signals.
    """
    # Step 1: Compute all signals
    signals = {
        "typography_alignment": measure_typography_alignment(spans),
        "spacing_continuity": measure_spacing_continuity(spans),
        "content_coherence": measure_content_coherence(spans),
        "visual_containment": measure_visual_containment(spans),
        "role_entity_presence": measure_role_entity_presence(spans)
    }
    
    # Step 2: Apply weights
    weights = {
        "typography_alignment": 0.25,
        "spacing_continuity": 0.30,
        "content_coherence": 0.35,
        "visual_containment": 0.10,
        "role_entity_presence": 0.00  # Informational only
    }
    
    # Step 3: Compute weighted average
    weighted_sum = 0.0
    for name, signal in signals.items():
        weight = weights.get(name, 0.0)
        weighted_sum += signal.value * weight
    
    final_confidence = weighted_sum
    
    # Step 4: Apply threshold
    threshold = 0.60
    passes_threshold = final_confidence > threshold
    
    # Step 5: Build explanation
    signal_explanations = ", ".join([
        f"{name}: {signal.value:.2f} ({signal.reasoning})"
        for name, signal in signals.items()
    ])
    
    reasoning = (
        f"Weighted signals: {signal_explanations}. "
        f"Formula: {' + '.join([f'{w:.2f}*{s}' for s, w in weights.items() if w > 0])}. "
        f"Result: {final_confidence:.2f}. "
        f"Passes threshold ({threshold}): {passes_threshold}."
    )
    
    # Step 6: Create edge
    return ConfidenceEdge(
        entity_id=uuid.uuid4(),
        entity_type="entry",
        final_value=final_confidence,
        signals=signals,
        formula="weighted_average",
        aggregation_method="weighted_average",
        weights=weights,
        threshold=threshold,
        passes_threshold=passes_threshold,
        reasoning=reasoning,
        computed_at=datetime.now(),
        signal_count=len(signals),
        passing_signal_count=sum(1 for s in signals.values() if s.passes_threshold)
    )
```

### Section Confidence (From Entries)

```python
def calculate_section_confidence(
    section: SemanticSection,
    entry_confidence_graph: dict[UUID, ConfidenceEdge]
) -> ConfidenceEdge:
    """
    Calculate section confidence as minimum entry confidence.
    
    Rationale: Section is only as strong as its weakest entry.
    """
    entry_confidences = [
        entry_confidence_graph[entry_id].final_value
        for entry_id in section.entry_ids
        if entry_id in entry_confidence_graph
    ]
    
    if not entry_confidences:
        section_confidence = 0.5  # Unknown (no entries)
    else:
        # Use minimum: section is as strong as weakest entry
        section_confidence = min(entry_confidences)
    
    signals = {
        "entry_confidence_min": ConfidenceSignal(
            name="entry_confidence_min",
            description="Weakest entry confidence",
            measurement_method="min(entry_confidences)",
            value=section_confidence,
            source="entry_confidence_graph",
            signal_reliability=0.95,
            reasoning=f"Minimum of {len(entry_confidences)} entry confidences"
        )
    }
    
    return ConfidenceEdge(
        entity_id=section.id,
        entity_type="section",
        final_value=section_confidence,
        signals=signals,
        formula="min(entry_confidences)",
        aggregation_method="minimum",
        weights={"entry_confidence_min": 1.0},
        threshold=0.60,
        passes_threshold=section_confidence > 0.60,
        reasoning=f"Section confidence = min(entries) = {section_confidence:.2f}",
        computed_at=datetime.now(),
        signal_count=1,
        passing_signal_count=1 if section_confidence > 0.60 else 0
    )
```

---

## Penalty System

### Penalties as Signal Modifiers

Penalties reduce confidence when adverse conditions detected:

```python
def apply_penalties_to_entry_confidence(
    base_confidence: float,
    entry: SemanticEntry,
    conditions: dict
) -> tuple[float, str]:
    """
    Apply penalties to reduce confidence when conditions warrant.
    """
    penalties = []
    adjusted_confidence = base_confidence
    
    # Penalty 1: Visual containment crossing
    if conditions.get("crosses_visual_valley"):
        penalty = 0.15  # Reduce by 15%
        adjusted_confidence *= (1.0 - penalty)
        penalties.append(f"Visual valley crossing: -{penalty:.2f}")
    
    # Penalty 2: Micro-boundary friction
    if "micro_boundary_decay" in conditions:
        decay = conditions["micro_boundary_decay"]
        penalty = 1.0 - decay  # Decay factor becomes penalty
        adjusted_confidence *= decay
        penalties.append(f"Micro-boundary decay: ×{decay:.2f}")
    
    # Penalty 3: Ambiguous role detection
    if conditions.get("ambiguous_role_detected"):
        penalty = 0.10
        adjusted_confidence *= (1.0 - penalty)
        penalties.append(f"Ambiguous role: -{penalty:.2f}")
    
    # Penalty 4: Missing expected fields
    if conditions.get("missing_date_field"):
        penalty = 0.05
        adjusted_confidence *= (1.0 - penalty)
        penalties.append(f"Missing date: -{penalty:.2f}")
    
    # Ensure non-negative
    adjusted_confidence = max(0.0, min(1.0, adjusted_confidence))
    
    penalty_explanation = ", ".join(penalties) if penalties else "No penalties"
    
    return adjusted_confidence, penalty_explanation
```

### Penalty Propagation (NOT Recursive)

Penalties do NOT cascade through the graph. Each entry calculated independently:

```python
# CORRECT: Each entry calculates penalties independently
for entry in entries:
    base_confidence = calculate_base_confidence(entry)
    adjusted_confidence, penalties = apply_penalties_to_entry_confidence(
        base_confidence,
        entry,
        conditions_for_entry
    )
    entry.confidence = adjusted_confidence

# WRONG: Penalties cascade from entry → section → document
entry.confidence = 0.70
section.confidence = entry.confidence * 0.9  # Cascades penalty (WRONG)
document.confidence = section.confidence * 0.9  # Further cascades (WRONG)
```

---

## Ambiguity Thresholds

### Confidence Thresholds

| Threshold | Confidence Range | Interpretation | Action |
|-----------|------------------|-----------------|--------|
| **Clear** | >= 0.80 | High confidence | Accept entry |
| **Borderline** | 0.60-0.80 | Moderate confidence | Accept but flag |
| **Ambiguous** | < 0.60 | Low confidence | Flag ambiguity |

### Margin-Based Ambiguity

When top two candidates too close, surface ambiguity:

```python
def detect_ambiguity_from_margins(
    candidate_labels: list[dict],  # [{"label": str, "confidence": float}]
    margin_threshold: float = 0.15
) -> tuple[bool, list[str]]:
    """
    Detect ambiguity when confidence margin too small.
    """
    if len(candidate_labels) < 2:
        return False, []
    
    # Sort by confidence
    sorted_candidates = sorted(
        candidate_labels,
        key=lambda x: x["confidence"],
        reverse=True
    )
    
    top_confidence = sorted_candidates[0]["confidence"]
    second_confidence = sorted_candidates[1]["confidence"]
    margin = top_confidence - second_confidence
    
    if margin < margin_threshold:
        flags = ["confidence_margin_too_small"]
        return True, flags
    
    return False, []
```

### Multi-Candidate Ambiguity

When multiple candidates within 0.10 of each other:

```python
def detect_multiple_valid_interpretations(
    candidate_labels: list[dict],
    cluster_threshold: float = 0.10
) -> tuple[bool, list[str]]:
    """
    Detect when multiple candidates valid.
    """
    if len(candidate_labels) < 2:
        return False, []
    
    confidences = [c["confidence"] for c in candidate_labels]
    sorted_confs = sorted(confidences, reverse=True)
    
    # Count how many within cluster_threshold of top
    top_conf = sorted_confs[0]
    clustered = sum(1 for c in sorted_confs if top_conf - c <= cluster_threshold)
    
    if clustered >= 2:
        flags = ["multiple_valid_interpretations"]
        return True, flags
    
    return False, []
```

### Parser Refusal Condition

When confidence margin < 0.05:

```python
def should_parser_refuse_certainty(
    candidate_labels: list[dict],
    refusal_threshold: float = 0.05
) -> bool:
    """
    Determine if parser should refuse to choose.
    """
    if len(candidate_labels) < 2:
        return False
    
    sorted_candidates = sorted(
        candidate_labels,
        key=lambda x: x["confidence"],
        reverse=True
    )
    
    top_confidence = sorted_candidates[0]["confidence"]
    second_confidence = sorted_candidates[1]["confidence"]
    margin = top_confidence - second_confidence
    
    return margin < refusal_threshold
```

---

## Confidence Explainability Requirements

### Full Transparency Contract

Every confidence must be explainable by:

1. **Signal Breakdown**: Which signals contributed, with values
2. **Thresholds**: What thresholds applied, which passed/failed
3. **Weights**: How signals weighted, why
4. **Penalties**: What penalties applied, why
5. **Aggregate Formula**: Exact calculation shown
6. **Final Value**: Confidence computed, threshold result

### Sample Explanation (Rendered to UI)

```
Entry: "Senior Software Engineer at Acme Corp (2018-2022)"

CONFIDENCE: 0.75 / 1.00 (Moderate — Borderline Case)

SIGNAL BREAKDOWN:
  ✓ Typography Alignment: 0.80
    → Font sizes: [12.0, 12.0, 11.8] pt
    → Coefficient of variation: 0.008
    → Assessment: Highly consistent fonts
  
  ✓ Spacing Continuity: 0.85
    → Line gaps: [14px, 14px, 13px]
    → Rhythm stability: 0.85
    → Assessment: Regular vertical spacing
  
  ✓ Content Coherence: 0.65
    → Has title: YES ("Senior Software Engineer")
    → Has organization: YES ("Acme Corp")
    → Has date range: YES ("2018-2022")
    → Assessment: All role fields present
  
  ✗ Visual Containment: 0.40
    → Visual valleys detected: 1
    → Crosses valley: YES (at y=445px)
    → Penalty: -0.15 (crosses visual boundary)
    → Assessment: Entry spans visual gap

WEIGHTED AGGREGATION:
  (0.80 × 0.25) + (0.85 × 0.30) + (0.65 × 0.35) + (0.40 × 0.10)
  = 0.20 + 0.255 + 0.228 + 0.04
  = 0.723 → rounded to 0.72 → displayed as 0.75

THRESHOLD DECISION:
  Threshold: 0.60
  Confidence: 0.75
  Status: ✓ PASSES (0.75 > 0.60)
  Decision: Accept entry

ALTERNATIVE INTERPRETATIONS:
  The system considered other labels with lower confidence:
  1. "Experience" (0.75) — SELECTED
  2. "Education" (0.62) — Too close to #1?
     Margin: 0.13 (< 0.15 threshold)
  3. "Research" (0.58) — Clearly lower

AMBIGUITY FLAGS:
  ⚠ Confidence margin to #2 candidate (0.13) is below ideal (0.15)
  This entry might reasonably be "Education" as well
  Consider reviewing if "Education" is valid

---

WHAT WOULD MAKE THIS ENTRY MORE CERTAIN?
  • Keep entry in single visual region (avoid valley crossing)
  • Ensure consistent typography across all spans
  • Include additional semantic role indicators
```

---

## Confidence in Mutations

When user corrects an entry, record confidence context:

```python
def record_confidence_context_in_mutation(
    entry_id: UUID,
    old_label: str,
    new_label: str,
    confidence_edge: ConfidenceEdge
) -> dict:
    """
    Record confidence context when user corrects entry.
    """
    return {
        "entry_id": entry_id,
        "old_label": old_label,
        "parser_confidence": confidence_edge.final_value,
        "parser_reasoning": confidence_edge.reasoning,
        "signals_at_time": {
            name: {
                "value": signal.value,
                "passes_threshold": signal.passes_threshold
            }
            for name, signal in confidence_edge.signals.items()
        },
        "user_correction_type": "manual_override",
        "user_confidence": None  # Not collected (yet)
    }
```

---

## Confidence Graph Persistence

```python
def save_confidence_graph(
    graph: ConfidenceGraph,
    document_id: str,
    artifact_store: ArtifactStore
) -> None:
    """Save confidence graph for audit/replay"""
    artifact_store.save_json(
        f"artifact_store/{document_id}/confidence_graph.json",
        graph.model_dump_json()
    )

def load_confidence_graph(
    document_id: str,
    artifact_store: ArtifactStore
) -> ConfidenceGraph:
    """Load confidence graph for inspection"""
    data = artifact_store.load_json(
        f"artifact_store/{document_id}/confidence_graph.json"
    )
    return ConfidenceGraph.model_validate(data)
```

---

## Validation Rules

1. **Every confidence must have signals**: No opaque scores
2. **Every signal must have source**: No measurement without data
3. **Weights must sum to 1.0**: Or explicitly weighted differently
4. **Thresholds must be documented**: Why 0.60? Why 0.15?
5. **Penalties must be named**: Not hidden in formula
6. **Ambiguity must surface**: Not suppressed

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF confidence-graph.md**
