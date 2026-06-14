# Ambiguity System — Semantic Uncertainty Management

**Document Classification:** System Architecture Governance  
**Status:** Active — Binding on all ambiguity handling  
**Last Updated:** 2026-05-27  
**Authority:** Core Architecture Team

---

## Purpose

This document formalizes the ambiguity system: how the system acknowledges, tracks, and surfaces semantic uncertainty. Ambiguity is a first-class semantic concept, not a parser failure to overcome.

---

## Core Principle: Ambiguity is Legitimate

```
Ambiguity is NOT parser failure.
Ambiguity is NOT missing data.
Ambiguity IS an inherent property of resume structure.

Some entities are genuinely multi-dimensional:
  • Teaching Fellowship (education? experience? research?)
  • Research Assistant (internship? student? employee?)
  • Clinical Residency (training? employment? education?)
```

The parser's job is to acknowledge ambiguity, not force false certainty.

---

## Ambiguity Flags

### Flag Types

An ambiguity flag is a named, documented reason why an entry can be validly interpreted multiple ways.

```python
@dataclass
class AmbiguityFlag:
    """Named ambiguity condition"""
    
    flag_type: str                              # e.g., "academic_role_overlap"
    severity: str                               # "low", "medium", "high"
    description: str                            # Human-readable
    
    # Evidence
    evidence: dict                              # Supporting data
    confidence: float                           # 0.0-1.0 (certainty of ambiguity)
    
    # Candidates
    valid_interpretations: list[str]            # All valid labels
    confidence_values: dict[str, float]         # Per-label confidence
```

### Standard Flag Types

| Flag | Severity | Triggers | Valid Interpretations |
|------|----------|----------|----------------------|
| `academic_role_overlap` | High | Title contains {fellow, resident, scholar} AND org contains {university, institute} | education, experience |
| `employment_education_boundary` | High | Title contains {internship, apprentice, trainee} | experience, education |
| `research_role_ambiguity` | Medium | Title contains {researcher, scientist, engineer} in academic context | experience, research |
| `dual_degree_program` | Medium | Text contains {joint, double, dual, combined} + {degree, program} | education (multi-label) |
| `volunteer_vs_employment` | Low | Duration < 6 months, no salary mentioned | experience (flagged for review) |
| `startup_experience_unclear` | Medium | Organization is user's own company | experience (flagged for review) |
| `certification_vs_education` | Low | Duration < 1 month AND credential title contains {cert, course} | education (flagged for review) |
| `location_ambiguity` | Low | Multiple locations mentioned in single entry | unclear (for UI to surface) |

### Example: academic_role_overlap

```python
def detect_academic_role_overlap_ambiguity(
    entry: SemanticEntry,
    spans: list[EvidenceSpan]
) -> AmbiguityFlag | None:
    """
    Detect teaching fellowship / residency ambiguity.
    """
    text_content = " ".join(s.text for s in spans).lower()
    
    academic_titles = [
        "fellow", "fellowship", "resident", "residency",
        "scholar", "post-doc", "postdoc"
    ]
    academic_orgs = [
        "university", "institute", "college", "academy",
        "research center", "lab", "laboratory"
    ]
    
    has_academic_title = any(t in text_content for t in academic_titles)
    has_academic_org = any(o in text_content for o in academic_orgs)
    
    if has_academic_title and has_academic_org:
        return AmbiguityFlag(
            flag_type="academic_role_overlap",
            severity="high",
            description=(
                "Role (fellow/resident/scholar) in academic setting "
                "could be education or experience depending on context"
            ),
            evidence={
                "academic_titles_found": [t for t in academic_titles if t in text_content],
                "academic_orgs_found": [o for o in academic_orgs if o in text_content],
                "text_sample": text_content[:200]
            },
            confidence=0.85,
            valid_interpretations=["Education", "Experience"],
            confidence_values={
                "Education": 0.65,
                "Experience": 0.60
            }
        )
    
    return None
```

---

## Ambiguity Lifecycle

### Phase 1: Detection

**When**: During reconstruction pipeline

**Trigger**: When confidence margin < threshold OR multiple valid interpretations detected

**Procedure**:

```python
def detect_all_ambiguities(
    entry: SemanticEntry,
    base_isr: ResumeISR,
    confidence_edge: ConfidenceEdge
) -> list[AmbiguityFlag]:
    """
    Run all ambiguity detectors for entry.
    """
    ambiguity_flags = []
    spans = base_isr.get_spans(entry.span_ids)
    
    # Detector 1: Academic role overlap
    flag = detect_academic_role_overlap_ambiguity(entry, spans)
    if flag:
        ambiguity_flags.append(flag)
    
    # Detector 2: Employment-education boundary
    flag = detect_employment_education_boundary_ambiguity(entry, spans)
    if flag:
        ambiguity_flags.append(flag)
    
    # Detector 3: Research role ambiguity
    flag = detect_research_role_ambiguity(entry, spans)
    if flag:
        ambiguity_flags.append(flag)
    
    # Detector 4: Confidence margin-based ambiguity
    if confidence_edge.final_value < 0.60:
        ambiguity_flags.append(AmbiguityFlag(
            flag_type="low_confidence_ambiguity",
            severity="medium",
            description=f"Confidence ({confidence_edge.final_value:.2f}) below threshold",
            evidence={"confidence": confidence_edge.final_value},
            confidence=0.90,
            valid_interpretations=confidence_edge.top_candidates,
            confidence_values={c["label"]: c["confidence"] for c in confidence_edge.top_candidates}
        ))
    
    # Detector 5: Multi-candidate clustering
    if len(entry.section_candidates) >= 2:
        top_conf = entry.section_candidates[0]["confidence"]
        second_conf = entry.section_candidates[1]["confidence"]
        if top_conf - second_conf < 0.15:
            ambiguity_flags.append(AmbiguityFlag(
                flag_type="candidate_clustering",
                severity="medium",
                description=f"Top candidates too close ({top_conf:.2f} vs {second_conf:.2f})",
                evidence={"top_confidence": top_conf, "second_confidence": second_conf},
                confidence=0.80,
                valid_interpretations=[c["label"] for c in entry.section_candidates[:3]],
                confidence_values={c["label"]: c["confidence"] for c in entry.section_candidates[:3]}
            ))
    
    return ambiguity_flags
```

### Phase 2: Storage

**When**: During entry creation (Phase 1 → Phase 2)

**Procedure**:

```python
def store_ambiguity_flags_in_entry(
    entry: SemanticEntry,
    ambiguity_flags: list[AmbiguityFlag]
) -> None:
    """
    Store flags in entry object.
    """
    entry.ambiguity_flags = ambiguity_flags
    
    # Also store explicit candidates (for coexistence)
    if any(f.flag_type == "academic_role_overlap" for f in ambiguity_flags):
        # Entry can be both education and experience
        entry.valid_interpretations = ["Education", "Experience"]
```

### Phase 3: UI Surfacing

**When**: User opens document in UI

**Procedure**:

```python
# Frontend component (React)
function Entry({ entry, ambiguityFlags }) {
  const hasAmbiguity = ambiguityFlags.length > 0;
  
  return (
    <div className={hasAmbiguity ? "entry-ambiguous" : "entry-clear"}>
      <div className="entry-header">
        {entry.title}
        {hasAmbiguity && <span className="ambiguity-indicator">⚠</span>}
      </div>
      
      {hasAmbiguity && (
        <div className="ambiguity-panel">
          <h4>Ambiguity Detected</h4>
          {ambiguityFlags.map(flag => (
            <div key={flag.flag_type} className="flag">
              <strong>{flag.flag_type}</strong>
              <p>{flag.description}</p>
              <p>Valid interpretations:</p>
              <ul>
                {flag.valid_interpretations.map(interp => (
                  <li key={interp}>
                    {interp} ({flag.confidence_values[interp]?.toFixed(2)})
                  </li>
                ))}
              </ul>
              {flag.severity === "high" && (
                <button>Choose interpretation</button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

### Phase 4: Resolution

**When**: User interacts with ambiguous entry

**Options**:

1. **Select Single Interpretation**
   ```python
   mutation = SemanticMutation(
       type="resolve_ambiguity_single",
       target_entry_id=entry.id,
       old_value={"flags": entry.ambiguity_flags},
       new_value={"selected_interpretation": "Education"}
   )
   ```

2. **Accept Multiple Interpretations**
   ```python
   mutation = SemanticMutation(
       type="resolve_ambiguity_multi",
       target_entry_id=entry.id,
       old_value={"flags": entry.ambiguity_flags},
       new_value={"selected_interpretations": ["Education", "Experience"]}
   )
   ```

3. **Mark for Manual Review** (don't resolve)
   ```python
   mutation = SemanticMutation(
       type="flag_for_manual_review",
       target_entry_id=entry.id,
       old_value={},
       new_value={"requires_human_review": True}
   )
   ```

---

## Parser Refusal

### Definition

Parser refusal occurs when the parser explicitly declines to assign semantic structure because evidence is insufficient.

### Refusal Conditions

| Condition | Trigger | Action |
|-----------|---------|--------|
| **Confidence margin < 0.05** | Top two candidates within 5% | Return uncertain |
| **Ambiguity flags > 2** | Multiple overlaps detected | Return uncertain |
| **Visual/semantic conflict** | Geometry + content contradict | Return uncertain |
| **Required fields missing** | No title OR no organization | Return uncertain |
| **Content incoherence** | No semantic role detected | Return uncertain |

### Example: Refusal Logic

```python
def should_parser_refuse_certainty(
    entry: SemanticEntry,
    confidence_edge: ConfidenceEdge,
    ambiguity_flags: list[AmbiguityFlag]
) -> tuple[bool, str]:
    """
    Determine if parser should refuse to classify entry.
    """
    # Check 1: Confidence margin too small
    if len(confidence_edge.top_candidates) >= 2:
        top_conf = confidence_edge.top_candidates[0]["confidence"]
        second_conf = confidence_edge.top_candidates[1]["confidence"]
        if top_conf - second_conf < 0.05:
            return (True, "Confidence margin < 0.05 (top two candidates equally likely)")
    
    # Check 2: Too many ambiguity flags
    high_severity_flags = [f for f in ambiguity_flags if f.severity == "high"]
    if len(high_severity_flags) > 1:
        return (True, f"Multiple high-severity ambiguities: {len(high_severity_flags)}")
    
    # Check 3: Visual-semantic conflict
    visual_confidence = confidence_edge.signals.get("visual_containment", {}).value
    content_confidence = confidence_edge.signals.get("content_coherence", {}).value
    if visual_confidence < 0.30 and content_confidence > 0.70:
        # Geometry says no, content says yes → conflict
        return (True, "Visual geometry contradicts semantic content")
    
    # Check 4: Required fields
    has_title = any("title" in str(s.text).lower() for s in entry.spans)
    has_org = any("org" in str(s.text).lower() for s in entry.spans)
    if not (has_title and has_org):
        return (True, "Missing title or organization field")
    
    return (False, "")
```

### Uncertain Entry Representation

```python
class UncertainEntry(SemanticEntry):
    """Entry where parser refused to classify"""
    
    status: str = "parser_uncertain"
    requires_human_review: bool = True
    
    # No entry_type assigned (left as None)
    entry_type: str | None = None
    
    # Explicit candidates for user choice
    candidate_labels: list[dict] = Field(default_factory=list)
    
    # Reason for refusal
    refusal_reason: str
    refusal_confidence: float  # 0.0-1.0 (how certain is parser that it's uncertain?)
```

### UI Handling of Uncertain Entries

```python
// React component
function UncertainEntryWidget({ entry }) {
  const [userChoice, setUserChoice] = useState(null);
  
  if (entry.status !== "parser_uncertain") {
    return <RegularEntry entry={entry} />;
  }
  
  return (
    <div className="uncertain-entry-widget">
      <div className="alert alert-info">
        <h3>⚠️ Parser Uncertain — Please Choose</h3>
        <p>{entry.refusal_reason}</p>
      </div>
      
      <div className="entry-content">
        <h4>{entry.title}</h4>
        <p>{entry.organization}</p>
      </div>
      
      <div className="candidate-chooser">
        <p>What type of entry is this?</p>
        {entry.candidate_labels.map(candidate => (
          <button
            key={candidate.label}
            onClick={() => setUserChoice(candidate.label)}
            className={userChoice === candidate.label ? "selected" : ""}
          >
            {candidate.label}
            <span className="confidence">({candidate.confidence.toFixed(2)})</span>
          </button>
        ))}
      </div>
      
      <button onClick={() => submitChoice(entry.id, userChoice)}>
        Confirm Choice
      </button>
    </div>
  );
}
```

---

## Coexistence of Interpretations

### Definition

An entry may have multiple labels simultaneously if ambiguity is fundamental.

### Example: Teaching Fellowship

```python
teaching_fellowship_entry = SemanticEntry(
    id=uuid.uuid4(),
    title="Teaching Fellowship",
    organization="MIT",
    
    # Multiple valid interpretations
    assigned_labels=["Education"],  # Primary parser choice
    
    candidate_labels=[
        {"label": "Education", "confidence": 0.65},
        {"label": "Experience", "confidence": 0.60},
        {"label": "Research", "confidence": 0.58}
    ],
    
    # User explicitly chose coexistence
    user_selected_labels=["Education", "Experience"],  # Both valid
    
    ambiguity_flags=[
        AmbiguityFlag(
            flag_type="academic_role_overlap",
            valid_interpretations=["Education", "Experience"]
        )
    ]
)
```

### Coexistence Rules

1. **User must explicitly select coexistence** (not automatic)
2. **Coexistence preserved in mutations**
3. **Query must handle multi-label entries**
4. **Display must show all labels**

### Querying Multi-Label Entries

```python
# Get entries in "Education" section
education_entries = [e for e in entries if "Education" in e.user_selected_labels]

# This includes teaching fellowship (has both Education + Experience)
# Query must be inclusive, not exclusive

# To query "Experience" only (excluding overlaps):
experience_only = [
    e for e in entries 
    if "Experience" in e.user_selected_labels
    and len(e.user_selected_labels) == 1
]

# Teaching fellowship would be excluded from "Experience only"
# But included in "Experience or similar"
```

---

## Ambiguity Graph

The ambiguity graph tracks all ambiguities across document:

```python
@dataclass
class AmbiguityGraph:
    """Complete ambiguity tracking"""
    
    document_id: str
    computed_at: datetime
    
    # Flags by entry
    flags_by_entry: dict[UUID, list[AmbiguityFlag]]
    
    # Statistics
    ambiguous_entry_count: int              # Entries with flags
    high_severity_count: int                # High-severity flags
    parser_refused_count: int               # Uncertain entries
    multi_label_count: int                  # Coexistence entries
    
    # Query helpers
    def get_ambiguous_entries(self) -> list[UUID]:
        return [eid for eid, flags in self.flags_by_entry.items() if flags]
    
    def get_parser_refused_entries(self) -> list[UUID]:
        return [eid for eid, flags in self.flags_by_entry.items()
                if any(f.flag_type == "parser_uncertain" for f in flags)]
```

---

## Forbidden Patterns

### ✗ NO: Hiding Ambiguity

```python
# WRONG: Ambiguity detected but suppressed
ambiguity_flags = detect_ambiguities(entry)
if ambiguity_flags:
    # Hide from user
    entry.ambiguity_flags = []  # WRONG
    entry.section_candidates = [top_candidate]  # Show only best
```

### ✗ NO: Forcing Binary Choice

```python
# WRONG: User didn't select, system forced choice
if entry.status == "parser_uncertain":
    # Autonomous resolution
    entry.entry_type = entry.candidate_labels[0]["label"]  # WRONG
    entry.status = "resolved"  # WRONG
```

### ✗ NO: Treating Ambiguity as Failure

```python
# WRONG: Ambiguity is failure, try harder
if ambiguous(entry):
    # Apply more heuristics
    entry = apply_complex_heuristic(entry)  # WRONG
    # Might fix ambiguity, but likely breaks determinism
```

### ✗ NO: Overriding User Resolution

```python
# WRONG: User chose coexistence, system overrides
user_choice = ["Education", "Experience"]
entry.user_selected_labels = [user_choice[0]]  # Only first
```

---

## Ambiguity Metrics

### Dashboard Stats

```python
def compute_ambiguity_statistics(
    ambiguity_graph: AmbiguityGraph
) -> dict:
    """Compute metrics for dashboard"""
    
    flags = []
    for entry_flags in ambiguity_graph.flags_by_entry.values():
        flags.extend(entry_flags)
    
    return {
        "total_entries": sum(1 for _ in ambiguity_graph.flags_by_entry),
        "ambiguous_entries": ambiguity_graph.ambiguous_entry_count,
        "ambiguity_rate": ambiguity_graph.ambiguous_entry_count / len(ambiguity_graph.flags_by_entry),
        
        "total_flags": len(flags),
        "high_severity": ambiguity_graph.high_severity_count,
        "medium_severity": sum(1 for f in flags if f.severity == "medium"),
        "low_severity": sum(1 for f in flags if f.severity == "low"),
        
        "parser_refused": ambiguity_graph.parser_refused_count,
        "multi_label": ambiguity_graph.multi_label_count,
        
        "top_flag_types": Counter(f.flag_type for f in flags).most_common(5)
    }
```

---

## Document History

| Date | Version | Change |
|------|---------|--------|
| 2026-05-27 | 1.0 | Initial release |

---

**END OF ambiguity-system.md**
