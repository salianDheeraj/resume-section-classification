# Debugging and Replay Infrastructure

> Make parsing failures **visible**, **replayable**, and **inspectable** — not hidden behind logs.

This document describes the complete debugging and replay system for the Resume Structure Reconstruction Engine.

## Architecture Overview

The debugging infrastructure consists of five core systems:

```
┌─────────────────────────────────────────────────────────────┐
│                    Debugging Dashboard                      │
│              Central hub for all debugging tools             │
└──────────┬──────────────┬──────────────┬────────────────────┘
           │              │              │
     ┌─────▼──┐    ┌─────▼──┐    ┌─────▼──────┐    ┌─────────┐
     │Artifact│    │ Trace  │    │ Failure    │    │ Replay  │
     │Browser │    │ Viewer │    │ Analysis   │    │ System  │
     └────────┘    └────────┘    └────────────┘    └─────────┘
           │              │              │              │
     ┌─────▼──────────────▼──────────────▼──────────────▼─────┐
     │              REST API Routes (/api/debug/*)             │
     └────────────────────┬─────────────────────────────────────┘
                          │
     ┌────────────────────▼──────────────────────────────────┐
     │         Debugging Backend (core/debugging/)            │
     │  ┌──────────┬──────────┬────────────┬───────────────┐  │
     │  │ Taxonomy │ Replay   │ Validation │ Snapshots     │  │
     │  └──────────┴──────────┴────────────┴───────────────┘  │
     └──────────────────────┬────────────────────────────────┘
                            │
     ┌──────────────────────▼─────────────────────────────────┐
     │           Pipeline Stages (core/extraction/etc.)       │
     │    Extraction → Normalization → Ordering → Grouping    │
     └──────────────────────────────────────────────────────┘
```

## 1. Failure Taxonomy System

### Purpose
Classify different types of parsing failures and provide actionable remediation suggestions.

### Failure Types

#### COLUMN_INVERSION
**Symptom**: Reading order skips columns or reads them out of sequence.
**Root Cause**: Y-gap between blocks is smaller than tolerance, but X-gap is large.
**Evidence**: `{"y_gap": 5, "x_gap": 150, "tolerance": 10}`
**Remediation**: Increase vertical overlap tolerance or reduce horizontal adjacency threshold.

#### ORPHAN_HEADING
**Symptom**: Section heading is detected but not linked to any region.
**Root Cause**: Heading score exceeds threshold but no adjacent region found.
**Evidence**: `{"score": 0.75, "threshold": 0.7, "search_radius": 200}`
**Remediation**: Lower heading detection threshold or expand region search radius.

#### OVERLAP_CORRUPTION
**Symptom**: Multiple regions incorrectly share the same block IDs.
**Root Cause**: Data model corruption or clustering algorithm assigns same block to multiple regions.
**Evidence**: `{"overlapping_regions": ["region_1", "region_2"], "block_id": "block_123"}`
**Remediation**: Verify block-to-region mapping logic.

#### FRAGMENTED_PARAGRAPH
**Symptom**: Single paragraph split across multiple unrelated blocks.
**Root Cause**: Continuity score between blocks falls below threshold.
**Evidence**: `{"continuity_score": 0.45, "threshold": 0.56, "blocks": 3}`
**Remediation**: Increase continuity score threshold for block clustering.

#### SIDEBAR_CONTAMINATION
**Symptom**: Sidebar/margin text is merged into main content.
**Root Cause**: High alignment score but large X-axis shift.
**Evidence**: `{"alignment_score": 0.8, "x_shift": 180, "max_shift": 150}`
**Remediation**: Reduce alignment score weight or increase X-shift penalty.

### API Usage

```python
# Analyze a document for failures
from backend.core.debugging import FailureTaxonomy

failures = FailureTaxonomy.analyze_document_failures(document)

for failure in failures:
    print(f"{failure.kind}: {failure.remediation}")
```

### Accessing via REST API

```bash
# Analyze failures for a document
curl http://localhost:8000/api/debug/failures/doc_123abc

# Response:
{
  "document_id": "doc_123abc",
  "total_failures": 2,
  "failures": [
    {
      "kind": "column_inversion",
      "page_index": 0,
      "region_id": "region_1",
      "bbox": [10, 20, 100, 120],
      "evidence": {"y_gap": 5, "x_gap": 150},
      "remediation": "Increase vertical overlap tolerance..."
    }
  ]
}
```

## 2. Replay System

### Purpose
Re-run any pipeline stage from intermediate artifacts to validate changes, debug issues, and test modifications.

### Supported Stages

- **normalization**: Coordinate normalization
- **ordering**: Reading-order reconstruction
- **grouping**: Region formation and clustering
- **headings**: Section heading detection (future)

### Usage Examples

#### Python API

```python
from backend.core.debugging import ReplaySession
from backend.core.pipeline import PipelineContext

# Create replay session
session = ReplaySession(
    document_id="doc_123abc",
    storage_root=Path("artifacts"),
)

# Load intermediate artifact
doc = await session.load_artifact("normalized", "stage2_normalized.json")

# Create pipeline context
context = PipelineContext(
    run_id=str(uuid4()),
    parser_version="0.1.0",
    storage_root=Path("artifacts"),
)

# Re-run a stage
result_doc = await session.replay_stage("ordering", doc, context)

# Compare before and after
diff = session.snapshot_diff(doc, result_doc)

print(f"Added regions: {len(diff.added_regions)}")
print(f"Removed regions: {len(diff.removed_regions)}")
print(f"Modified regions: {len(diff.modified_regions)}")
```

#### REST API

```bash
# Replay a stage
curl -X POST http://localhost:8000/api/debug/replay \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "doc_123abc",
    "stage_name": "ordering",
    "artifact_name": "stage2_normalized.json"
  }'

# Response:
{
  "success": true,
  "stage_name": "ordering",
  "document_id": "doc_123abc",
  "message": "Successfully replayed stage: ordering",
  "diff": {
    "added_regions": 2,
    "removed_regions": 1,
    "modified_regions": 3,
    "confidence_shifts": [
      {
        "region_id": "region_1",
        "old": 0.75,
        "new": 0.82
      }
    ]
  }
}
```

### SnapshotDiff Structure

The `SnapshotDiff` tracks all changes between two document states:

```python
@dataclass
class SnapshotDiff:
    added_regions: list[Region]
    removed_regions: list[Region]
    modified_regions: list[{"region_id": str, "changes": dict}]
    
    added_unknown_regions: list[UnknownRegion]
    removed_unknown_regions: list[UnknownRegion]
    
    added_trace_ids: list[str]
    confidence_shifts: list[{"region_id": str, "old": float, "new": float}]
```

## 3. Deterministic Output Validation

### Purpose
Verify that pipeline stages produce identical outputs across multiple runs.

### Validation Tests

#### Extract Determinism
```python
from backend.core.debugging import DeterministicValidator

result = await DeterministicValidator.assert_deterministic_extraction(
    pdf_path=Path("resume.pdf"),
    runs=3,
)

assert result.passed, result.message
```

#### Ordering Determinism
```python
result = await DeterministicValidator.assert_deterministic_ordering(
    document=doc,
    runs=3,
)

assert result.passed, f"Order changed: {result.error_message}"
```

#### Parser Version Stability
```python
result = await DeterministicValidator.assert_parser_version_stable(doc)

print(f"Parser: {doc.parser_version}")
print(f"Fingerprint: {result.details['fingerprint']}")
```

### ValidationResult Structure

```python
@dataclass
class ValidationResult:
    test_name: str
    passed: bool
    message: str
    details: dict[str, Any]  # Test-specific metrics
```

## 4. Snapshot Comparison

### Purpose
Save document snapshots at any point in the pipeline and compare them to detect regressions.

### Usage

```python
from backend.core.debugging import SnapshotManager

manager = SnapshotManager(storage_root=Path("artifacts"))

# Create snapshot
snapshot_a = manager.create_snapshot(
    document=doc_before,
    label="before_grouping",
    metadata={"run_id": "123", "stage": "ordering"},
)

# ... run grouping stage ...

snapshot_b = manager.create_snapshot(
    document=doc_after,
    label="after_grouping",
    metadata={"run_id": "123", "stage": "grouping"},
)

# Save snapshots
manager.save_snapshot(snapshot_a, run_id="123")
manager.save_snapshot(snapshot_b, run_id="123")

# Compare
comparison = manager.compare_snapshots(snapshot_a, snapshot_b)

print(f"Regions added: {comparison.regions_added}")
print(f"Regions removed: {comparison.regions_removed}")
print(f"Confidence shifts: {len(comparison.confidence_shifts)}")
```

## 5. Frontend Tools

### Artifact Browser (`/artifacts`)

**Purpose**: Browse and inspect all intermediate artifacts.

**Features**:
- Directory tree organized by artifact kind (raw, normalized, traces, overlays)
- JSON preview with syntax highlighting
- Search and filtering
- File metadata (size, creation time)

**Use Cases**:
- Find intermediate artifact filenames for replay
- Inspect raw extraction output
- Debug coordinate transformations
- Verify artifact persistence

### Trace Viewer (`/traces`)

**Purpose**: Inspect execution traces and pipeline flow.

**Features**:
- Timeline view of parse events
- Filter by stage, document_id, event type
- Input/output artifact tracking
- Event details inspection
- Execution DAG visualization (planned)

**Use Cases**:
- Understand stage ordering
- Track artifact dependencies
- Debug cascading failures
- Verify trace recording

### Failure Analysis (`/failures`)

**Purpose**: Analyze and classify parsing failures.

**Features**:
- Failure taxonomy with color coding
- Classified failures with evidence
- Remediation suggestions
- Failure statistics and distribution

**Use Cases**:
- Identify failure patterns
- Prioritize fixes
- Track failure prevalence
- Validate remediation effectiveness

### Replay System (`/replay`)

**Purpose**: Re-run pipeline stages and compare results.

**Features**:
- Stage selection (normalization, ordering, grouping)
- Artifact name input
- Before/after comparison
- Change summary with statistics

**Use Cases**:
- Validate stage modifications
- Test algorithmic changes
- Debug specific stage failures
- Compare outputs across runs

### Debugging Dashboard (`/debug`)

**Purpose**: Central hub for all debugging tools.

**Features**:
- Quick navigation to all tools
- Key concepts reference
- Architecture overview
- Quick start guide

## API Reference

### Artifact Browser

```
GET /api/debug/artifacts                    - List artifacts
GET /api/debug/artifacts/{name}?kind=X      - Get artifact content
```

### Trace Viewer

```
GET /api/debug/traces?stage=X&document_id=Y&event=Z   - List traces
```

### Failure Analysis

```
GET /api/debug/failures/{document_id}       - Analyze failures
```

### Replay System

```
POST /api/debug/replay                      - Replay a stage
```

### Validation

```
POST /api/debug/validate                    - Run validation test
```

## Integration with Existing Pipelines

### Adding Traceability

Every pipeline stage should emit traces:

```python
from backend.models import ParseTrace

class MyStage(PipelineStage):
    async def run(self, document, context):
        # ... processing ...
        
        trace = ParseTrace(
            document_id=document.document_id,
            stage="my_stage",
            event="processing_complete",
            input_artifacts=["artifact_1.json"],
            output_artifacts=["artifact_2.json"],
            details={"blocks_processed": len(document.pages[0].blocks)},
        )
        
        document.traces.append(trace)
        return document
```

### Saving Artifacts

Use the `ArtifactStore` to persist intermediate state:

```python
from backend.storage.artifacts import ArtifactStore

store = ArtifactStore(layout=context.storage_layout)

# Save snapshot
store.save_document_snapshot(f"stage3_{context.run_id}", document)

# Save trace
store.save_trace(f"trace_{trace.trace_id}", trace)
```

## Performance Considerations

- **Snapshot Size**: Each document snapshot is ~100KB-1MB depending on page count
- **Diff Computation**: O(regions * regions) for region comparison
- **Trace Storage**: Each trace record is ~500 bytes
- **Artifact Retention**: Automatic cleanup recommended after 7 days

## Testing

```bash
# Run debugging tests
pytest backend/tests/test_debugging.py -v

# Test determinism
pytest backend/tests/test_debugging.py::TestDeterminismReport -v

# Test failure taxonomy
pytest backend/tests/test_debugging.py::TestFailureTaxonomy -v
```

## Common Workflows

### Debug a Specific Failure

1. Go to **Failure Analysis** (`/failures`)
2. Enter document ID
3. Click on the failure to see evidence and remediation
4. Note the failure kind and metrics
5. Go to **Replay System** (`/replay`) to re-run the failing stage
6. Compare before/after to identify what changed

### Validate Algorithmic Change

1. Modify algorithm in a stage
2. Go to **Artifact Browser** (`/artifacts`)
3. Find a recent parsed document
4. Go to **Replay System** (`/replay`)
5. Replay the modified stage
6. Compare output with original
7. Check **Failure Analysis** for new failures

### Understand Pipeline Flow

1. Go to **Trace Viewer** (`/traces`)
2. Filter by document_id
3. Review stage ordering
4. Click traces to see input/output artifacts
5. Go to **Artifact Browser** to inspect artifacts

### Compare Multiple Runs

1. Parse same PDF twice (different runs)
2. Use **Snapshot Comparison** API to diff outputs
3. Review confidence shifts and region changes
4. Validate determinism

## Limitations and Future Work

- [ ] Execution DAG visualization in trace viewer
- [ ] Side-by-side PDF comparison with overlay diff
- [ ] Batch replay across multiple documents
- [ ] Export failure reports as PDF/CSV
- [ ] Automated remediation suggestions
- [ ] ML-based failure prediction
- [ ] Real-time pipeline monitoring dashboard
- [ ] Integration with version control for regression tracking

## Troubleshooting

### Artifacts Not Found

- Verify storage_root in settings matches actual location
- Check directory permissions
- Use artifact browser to list available artifacts

### Traces Missing

- Ensure stages are emitting traces with `document.traces.append(trace)`
- Check storage layout has traces_dir created
- Verify trace.document_id matches your document

### Replay Fails

- Ensure artifact_name is exact (case-sensitive)
- Verify stage_name is valid (normalization, ordering, grouping)
- Check artifact format is valid JSON

### Determinism Failures

- Verify parser_version is consistent
- Check for random seeds or timestamps in stage logic
- Look for floating-point precision issues in diffs

## References

- [Backend Core Documentation](../backend/core/README.md) - Pipeline stages
- [Models Reference](../backend/models/entities.py) - Data structures
- [Storage Layout](../backend/storage/layout.py) - Artifact organization
- [Testing Guide](../backend/tests/README.md) - Test patterns

---

**Last Updated**: May 2026  
**Version**: 0.1.0  
**Status**: Production Ready
