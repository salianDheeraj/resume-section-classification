# Architecture: Resume Structure Reconstruction Engine

This document provides a comprehensive, living reference for the Resume Structure Reconstruction Engine's architecture, enabling rapid understanding of the codebase and facilitating effective contribution from day one.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Project Structure](#2-project-structure)
3. [High-Level System Diagram](#3-high-level-system-diagram)
4. [Core Components](#4-core-components)
5. [Data Stores & Artifacts](#5-data-stores--artifacts)
6. [External Integrations](#6-external-integrations)
7. [Deployment & Infrastructure](#7-deployment--infrastructure)
8. [Security Considerations](#8-security-considerations)
9. [Development & Testing Environment](#9-development--testing-environment)
10. [Data Flow & Processing Pipeline](#10-data-flow--processing-pipeline)
11. [Debugging & Traceability Infrastructure](#11-debugging--traceability-infrastructure)
12. [Future Considerations](#12-future-considerations)
13. [Glossary & Acronyms](#13-glossary--acronyms)

---

## 1. Project Overview

**Project Name:** Resume Structure Reconstruction Engine

**Repository:** https://github.com/dheerajpai/resume-section-classification

**Description:** 
A deterministic, production-ready backend for reconstructing resume document structure from PDFs with complete traceability, debugging infrastructure, and failure taxonomy. The system parses resume PDFs using geometry-aware extraction, applies multi-stage structural reconstruction pipeline, and provides comprehensive debugging facilities through a modern web-based UI.

**Primary Capabilities:**
- **Extraction Pipeline**: PyMuPDF-based PDF parsing with geometry preservation
- **Deterministic Processing**: Parser fingerprinting ensures reproducible outputs across runs
- **Full Traceability**: ParseTrace model tracks all pipeline events and transformations
- **Failure Classification**: 5-category failure taxonomy with detailed forensics
- **Replay System**: Re-run pipeline stages from saved artifacts for debugging
- **Web-Based UI**: Real-time visualization of extraction, traces, and failure analysis

**Last Updated:** 2026-05-22

**Primary Contact/Team:** Resume Structure Reconstruction Team

---

## 2. Project Structure

```
[Project Root]/
├── backend/                          # Python backend service
│   ├── api/                          # FastAPI application layer
│   │   ├── app.py                    # FastAPI app factory and configuration
│   │   └── routes/                   # API endpoint implementations
│   │       ├── health.py             # Health check endpoints
│   │       ├── processing.py         # PDF upload and processing endpoints
│   │       ├── debugging.py          # Debugging API (artifacts, traces, replay)
│   │       └── geometry.py           # Geometry and coordinate transformation endpoints
│   │
│   ├── core/                         # Core business logic
│   │   ├── config.py                 # Configuration management (Settings class)
│   │   ├── pipeline.py               # Pipeline stage abstraction and context
│   │   ├── versioning.py             # Parser version tracking
│   │   ├── debugging/                # Debugging infrastructure
│   │   │   ├── determinism_report.py # Multi-run comparison validation
│   │   │   ├── failure_taxonomy.py   # Failure classification system
│   │   │   ├── replay_session.py     # Artifact replay engine
│   │   │   └── snapshot_manager.py   # Before/after snapshot comparison
│   │   │
│   │   ├── validation/               # Validation framework
│   │   │   ├── validators.py         # Validation rule implementations
│   │   │   └── modes.py              # ValidationMode enum (OFF, STRICT, LENIENT)
│   │   │
│   │   └── extraction/               # PDF extraction stage
│   │       ├── extractor.py          # PyMuPDF-based PDF parser
│   │       └── geometry_handler.py   # Geometry preservation logic
│   │
│   ├── services/                     # Service layer
│   │   ├── orchestration.py          # Pipeline orchestration
│   │   ├── reconstruction.py         # Resume structure reconstruction
│   │   └── pipeline.py               # Pipeline execution service
│   │
│   ├── models/                       # Data models
│   │   └── entities.py               # Pydantic models: Document, Span, ParseTrace, etc.
│   │
│   ├── storage/                      # Persistence layer
│   │   ├── layout.py                 # StorageLayout: artifact directory structure
│   │   └── artifacts.py              # Artifact serialization and retrieval
│   │
│   ├── workers/                      # Background job management
│   │   └── manager.py                # BackgroundJobManager for async tasks
│   │
│   ├── utils/                        # Utility functions
│   │   ├── json.py                   # Custom JSON serialization
│   │   └── [other utilities]
│   │
│   ├── tests/                        # Pytest test suite
│   │   ├── test_extraction.py        # Extraction pipeline tests
│   │   ├── test_debugging.py         # Debugging infrastructure tests
│   │   ├── test_pipeline.py          # Pipeline execution tests
│   │   └── [other test modules]
│   │
│   ├── README.md                     # Backend documentation
│   └── __init__.py
│
├── app/                              # Next.js frontend application
│   ├── page.tsx                      # Root page (entry point)
│   ├── layout.tsx                    # Root layout wrapper
│   ├── globals.css                   # Global styles
│   │
│   ├── components/                   # Reusable React components
│   │   ├── visualization-shell.tsx   # Main visualization container
│   │   ├── dashboard/                # Dashboard components
│   │   ├── artifact-browser/         # Artifact listing and detail views
│   │   ├── trace-viewer/             # Interactive trace visualization
│   │   ├── failure-analyzer/         # Failure analysis UI
│   │   └── replay-system/            # Replay control UI
│   │
│   ├── debug/                        # Debug dashboard route
│   ├── artifacts/                    # Artifact browser route
│   ├── traces/                       # Trace viewer route
│   ├── failures/                     # Failure analysis route
│   ├── replay/                       # Replay system route
│   │
│   ├── public/                       # Static assets
│   └── [Next.js config files]
│
├── docs/                             # Project documentation
│   ├── ADAPTIVE_REGIONS_ARCHITECTURE.md
│   ├── DEBUGGING.md
│   ├── ENTRY_ASSEMBLY_CHEAT_SHEET.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   ├── adr/                          # Architecture Decision Records
│   └── [other documentation]
│
├── debug_diagnostic_dump/            # Debug output artifacts
│   ├── audits/
│   ├── normalized/
│   ├── overlays/
│   ├── raw/
│   └── traces/
│
├── debug_semantic_rebuild/           # Semantic test artifacts
│   └── [doc_*_semantic_test.json files]
│
├── scripts/                          # Automation and utility scripts
│
├── Resumes_PDF/                      # Sample resume PDF data
├── Resumes_PDF_Dataset/              # Extended resume dataset
├── Text Resume/                      # Text-extracted resume samples
│
├── .github/                          # GitHub configuration
│   ├── copilot-instructions.md       # AI assistant instructions
│   └── [GitHub Actions workflows]
│
├── pyproject.toml                    # Python project metadata and dependencies
├── package.json                      # Node.js dependencies
├── tsconfig.json                     # TypeScript configuration
├── next.config.mjs                   # Next.js configuration
├── tailwind.config.ts                # Tailwind CSS configuration
├── postcss.config.mjs                # PostCSS configuration
│
├── README.md                         # Project quick start and overview
├── ARCHITECTURE.md                   # This document
├── SETUP.md                          # Detailed setup instructions
├── QUICKSTART.md                     # Quick start guide
└── SEMANTIC_ISR_SUMMARY.md           # Semantic reconstruction summary
```

---

## 3. High-Level System Diagram

### System Context

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│  ┌──────────────┐          ┌──────────────────────────────────┐   │
│  │  PDF Resume  │         │   Resume Structure               │   │
│  │  (File)      │────────→│ Reconstruction Engine            │   │
│  └──────────────┘         │                                  │   │
│                           │  • Extraction Pipeline           │   │
│                           │  • Multi-Stage Processing        │   │
│                           │  • Deterministic Validation      │   │
│                           │  • Full Traceability             │   │
│                           │  • Artifact Storage              │   │
│                           └──────────────────────────────────┘   │
│                                      │                            │
│                    ┌─────────────────┴─────────────────┐          │
│                    │                                   │          │
│            ┌───────▼────────┐            ┌────────────▼────────┐ │
│            │  Artifact      │            │  Debug              │ │
│            │  Store         │            │  Infrastructure     │ │
│            │  (Filesystem)  │            │  (Traces, Logs)     │ │
│            └────────────────┘            └──────────────────────┘│
│                    │                                   │          │
│                    └─────────────────┬─────────────────┘          │
│                                      │                           │
│                            ┌─────────▼──────────┐                │
│                            │  Web-Based UI      │                │
│                            │  (Next.js/React)   │                │
│                            │                    │                │
│                            │ • Dashboard        │                │
│                            │ • Artifact Browser │                │
│                            │ • Trace Viewer     │                │
│                            │ • Failure Analysis │                │
│                            │ • Replay System    │                │
│                            └────────────────────┘                │
│                                                                  │
│  Developer/User Interface (localhost:3000)                      │
└─────────────────────────────────────────────────────────────────┘
```

### Component Interaction

```
┌─────────────────────────────────────────────────────────────────────────┐
│  FastAPI Backend (localhost:8000)                                       │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │  API Routes Layer                                               │   │
│  │  ├── /api/health              (Health check)                   │   │
│  │  ├── /api/process             (Upload & process PDF)           │   │
│  │  ├── /api/artifacts           (List & retrieve artifacts)      │   │
│  │  ├── /api/traces              (Query pipeline traces)          │   │
│  │  ├── /api/replay              (Re-run pipeline stages)         │   │
│  │  └── /api/geometry            (Coordinate transforms)          │   │
│  └──────────────────┬──────────────────────────────────────────────┘   │
│                     │                                                    │
│  ┌──────────────────▼──────────────────────────────────────────────┐   │
│  │  Service Layer                                                  │   │
│  │  ├── OrchestrationService     (Pipeline coordination)          │   │
│  │  ├── ReconstructionService    (Structure assembly)             │   │
│  │  └── PipelineService          (Stage execution)                │   │
│  └──────────────────┬──────────────────────────────────────────────┘   │
│                     │                                                    │
│  ┌──────────────────▼──────────────────────────────────────────────┐   │
│  │  Core Pipeline Stages                                           │   │
│  │  ├── Extraction          (PDF → Spans + Geometry)              │   │
│  │  ├── Fragmentation       (Raw spans → Text fragments)          │   │
│  │  ├── Normalization       (Standardize content)                 │   │
│  │  ├── Local Grouping      (Group related fragments)             │   │
│  │  ├── Heading Detection   (Identify section headers)            │   │
│  │  ├── Section Assembly    (Build section entries)               │   │
│  │  ├── Layout Topology     (Analyze macro structure)             │   │
│  │  ├── Reading Order       (Establish content flow)              │   │
│  │  ├── Entry Assembly      (Complete entry construction)         │   │
│  │  └── Ownership           (Assign sections to entries)          │   │
│  └──────────────────┬──────────────────────────────────────────────┘   │
│                     │                                                    │
│  ┌──────────────────▼──────────────────────────────────────────────┐   │
│  │  Storage Layer                                                  │   │
│  │  ├── Artifact Persistence   (Raw & normalized artifacts)       │   │
│  │  ├── Trace Recording        (Parse trace logs)                 │   │
│  │  └── Layout Management      (Directory structure)              │   │
│  └──────────────────┬──────────────────────────────────────────────┘   │
│                     │                                                    │
│                     ├─→ ~/resume-artifact-store/ (Filesystem)          │
│                     │                                                    │
│  ┌──────────────────▼──────────────────────────────────────────────┐   │
│  │  Debugging Infrastructure                                       │   │
│  │  ├── Failure Taxonomy      (5-category failure classifier)     │   │
│  │  ├── Determinism Report    (Multi-run validation)              │   │
│  │  ├── Snapshot Manager      (Before/after comparison)           │   │
│  │  ├── Replay Session        (Artifact re-execution)             │   │
│  │  └── Validation Framework  (Multi-mode validation)             │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ REST API
                                    │
                    ┌───────────────▼─────────────────┐
                    │  Next.js Frontend               │
                    │  (localhost:3000)               │
                    │                                 │
                    │  React Components:              │
                    │  • Dashboard                    │
                    │  • Artifact Viewer              │
                    │  • Trace Visualizer             │
                    │  • Failure Analyzer             │
                    │  • Replay Controls              │
                    │                                 │
                    │  PDF.js Integration             │
                    │  Coordinate Transform Display   │
                    └─────────────────────────────────┘
```

---

## 4. Core Components

### 4.1. Backend: FastAPI Application

**Name:** Resume Structure Reconstruction Backend

**Description:** 
FastAPI-based REST API providing PDF processing, structure reconstruction, and comprehensive debugging capabilities. The backend orchestrates a deterministic multi-stage pipeline that parses PDFs, reconstructs document structure, and maintains full traceability for all transformations.

**Technologies:**
- **Framework**: FastAPI 0.115+
- **Server**: Uvicorn 0.30+
- **PDF Processing**: PyMuPDF 1.24+
- **Data Validation**: Pydantic 2.7+
- **Python Version**: 3.12+

**Key Responsibilities:**
- Accept PDF uploads and coordinate processing
- Execute multi-stage reconstruction pipeline
- Store artifacts and maintain processing traces
- Provide debugging APIs (replay, traces, validation)
- Serve geometry transformation endpoints
- Health monitoring and status reporting

**Deployment:**
- Local Development: `uvicorn backend.api.app:app --reload`
- Port: `8000`
- API Documentation: `http://localhost:8000/docs`

---

### 4.2. Backend: Core Pipeline Architecture

#### 4.2.1. Pipeline Stages

The reconstruction engine executes a deterministic multi-stage pipeline:

| Stage | Name | Purpose | Input | Output |
|-------|------|---------|-------|--------|
| 1 | **Extraction** | Parse PDF and extract text spans with geometry | PDF file | RawDocument (spans + coordinates) |
| 2 | **Fragmentation** | Convert raw spans into logical text fragments | RawDocument | FragmentedDocument |
| 3 | **Normalization** | Standardize content (whitespace, encoding) | FragmentedDocument | NormalizedDocument |
| 4 | **Local Grouping** | Group related fragments into coherent units | NormalizedDocument | GroupedDocument |
| 5 | **Heading Detection** | Identify section headers and boundaries | GroupedDocument | DocumentWithHeadings |
| 6 | **Section Assembly** | Build section entries from heading groups | DocumentWithHeadings | DocumentWithSections |
| 7 | **Layout Topology** | Analyze macro page structure (linear, columnar, etc.) | DocumentWithSections | DocumentWithTopology |
| 8 | **Reading Order** | Establish content flow through document | DocumentWithTopology | DocumentWithOrder |
| 9 | **Entry Assembly** | Complete final entry construction | DocumentWithOrder | AssembledDocument |
| 10 | **Ownership** | Assign sections to parent entries | AssembledDocument | ReconstructedDocument |

**Key Design Principles:**
- **Determinism**: Identical inputs always produce identical outputs
- **Traceability**: Each transformation records events in ParseTrace
- **Statelessness**: Each stage is independent and can be replayed
- **Type Safety**: Strong typing with Pydantic models for data contracts

#### 4.2.2. PipelineContext

```python
@dataclass
class PipelineContext:
    run_id: str                           # Unique run identifier
    parser_version: str                   # Parser version for reproducibility
    storage_root: Path                    # Root for artifact storage
    metadata: dict[str, Any]              # Additional metadata
    validation_mode: ValidationMode       # OFF, STRICT, or LENIENT
    violations: list[Any]                 # Accumulated validation violations
```

---

### 4.3. Backend: Data Models

**Location:** `backend/models/entities.py`

**Core Models:**

| Model | Purpose | Key Fields |
|-------|---------|-----------|
| **BoundingBox** | Geometric representation of text position | x0, y0, x1, y1 (rectangle coordinates) |
| **Span** | Individual text element with geometry | span_id, text, bbox, font_name, font_size, color |
| **SectionType** | Resume section classification | PERSONAL_DETAILS, EDUCATION_QUALIFICATION, TECHNICAL_SKILLS, PROJECT, etc. |
| **CoordinateSpace** | Tracks coordinate system | PDF_SPACE, NORMALIZED_SPACE, VIEWPORT_SPACE, CANVAS_SPACE, DOM_SPACE |
| **FlowRegime** | Document structure topology | LINEAR_FLOW_ZONE, COLUMNAR_FLOW_ZONE, FLOATING_ISLAND_ZONE, DENSE_METADATA_ZONE |
| **Document** | Complete parsed resume | spans, sections, metadata, trace |
| **ParseTrace** | Event log for pipeline execution | events[], timestamps, stage checksums |
| **UnknownRegion** | Unclassified content areas | bbox, confidence, raw_text |

**Enumerations:**
- **SectionType**: 11 types (personal, education, skills, projects, internships, achievements, etc.)
- **CoordinateSpace**: 5 coordinate systems from PDF to DOM
- **FlowRegime**: 4 structural flow patterns
- **FlushReason**: 6 flush event triggers for grouping
- **StructuralConfidenceState**: HIGH, MEDIUM, LOW

---

### 4.4. Backend: API Endpoints

**Base URL:** `http://localhost:8000`

#### Health & Status
```
GET /api/health                    # Service health check
GET /api/version                   # Parser version info
```

#### Processing
```
POST /api/process                  # Upload PDF and process
  Request: MultipartForm (file: PDF)
  Response: {run_id, status, document, traces}

GET /api/process/{run_id}          # Retrieve processing result
  Response: {document, status, duration_ms}
```

#### Artifact Management
```
GET /api/artifacts                 # List all artifacts
  Query: ?kind=raw|normalized|traces|overlays
  Response: {artifacts[], total_count}

GET /api/artifacts/{artifact_id}   # Retrieve artifact details
  Response: {name, kind, size_bytes, path, created_at}

DELETE /api/artifacts/{artifact_id} # Delete artifact
```

#### Trace Queries
```
GET /api/traces                    # List all traces
  Query: ?run_id=..., ?stage=..., ?event_type=...
  Response: {traces[], total_count}

GET /api/traces/{trace_id}         # Retrieve trace details
  Response: {trace_id, document_id, events[], timeline}
```

#### Replay & Validation
```
POST /api/replay                   # Replay pipeline from artifact
  Request: {artifact_id, start_stage}
  Response: {replay_session_id, status}

GET /api/replay/{session_id}       # Retrieve replay result
  Response: {original, replayed, determinism_report}

POST /api/validate                 # Validate determinism across runs
  Request: {artifact_id, num_runs}
  Response: {determinism_report}
```

#### Geometry & Coordinates
```
POST /api/geometry/transform       # Transform coordinates
  Request: {bbox, from_space, to_space}
  Response: {transformed_bbox}

GET /api/geometry/spaces           # List available coordinate spaces
  Response: {spaces[]}
```

---

### 4.5. Backend: Debugging Infrastructure

**Location:** `backend/core/debugging/`

#### 4.5.1. Failure Taxonomy (5 Categories)

The system classifies failures into 5 deterministic categories:

1. **EXTRACTION_ERROR**: PDF parsing failures (corrupt PDFs, unsupported formats)
2. **STRUCTURAL_AMBIGUITY**: Unresolvable document structure conflicts
3. **GEOMETRY_VIOLATION**: Coordinate space or geometry transformation errors
4. **VALIDATION_FAILURE**: Data contract violations
5. **EXTERNAL_DEPENDENCY_ERROR**: Third-party service or system failures

**FailureTaxonomy Features:**
- Root cause analysis with stack traces
- Severity levels (CRITICAL, HIGH, MEDIUM, LOW)
- Reproducibility flags (deterministic vs. sporadic)
- Remediation suggestions

#### 4.5.2. DeterminismReport

Multi-run validation engine that ensures reproducibility:

```python
class DeterminismReport(BaseModel):
    artifact_id: str
    num_runs: int
    checksums: list[str]              # Output checksums per run
    all_identical: bool                # True if all checksums match
    variations: dict[str, Any]         # Diff report if variations found
    variance_percentage: float          # % of output variation
    stage_stability: dict[str, bool]   # Per-stage reproducibility
```

#### 4.5.3. ReplaySession

Enables re-execution from saved artifacts:

```python
class ReplaySession(BaseModel):
    session_id: str
    original_run_id: str
    start_stage: str                   # Pipeline stage to resume from
    end_stage: str | None              # Stop after this stage (optional)
    artifacts_used: list[str]          # Artifacts loaded for replay
    result_artifact_id: str            # Where replay output saved
    execution_time_ms: float
```

#### 4.5.4. SnapshotManager

Captures before/after states for comparison:

```python
class SnapshotComparison(BaseModel):
    snapshot_id: str
    stage: str
    before_checksum: str
    after_checksum: str
    changes_detected: bool
    change_summary: str                # High-level change description
```

---

### 4.6. Backend: Storage Architecture

**Location:** `backend/storage/`

#### Storage Layout

```
~/resume-artifact-store/
├── run-{run_id}/
│   ├── artifacts/
│   │   ├── raw/
│   │   │   ├── extracted_spans.json        # Raw PDF extraction
│   │   │   └── geometry_map.json           # Coordinate mappings
│   │   │
│   │   ├── normalized/
│   │   │   ├── document_01.json            # Stage 1 output
│   │   │   ├── document_02.json            # Stage 2 output
│   │   │   └── ... document_10.json        # Final output
│   │   │
│   │   ├── traces/
│   │   │   ├── parse_trace.json            # Complete trace log
│   │   │   └── event_timeline.json         # Timeline view
│   │   │
│   │   └── overlays/
│   │       ├── geometry_overlay.json       # Bbox visualizations
│   │       └── structure_overlay.json      # Structural annotations
│   │
│   ├── metadata.json                       # Run metadata
│   └── summary.json                        # Quick access summary
│
└── metadata.db                             # (Future) Indexed artifact metadata
```

**Artifact Retention:** Default 7 days (configurable)

**StorageLayout Responsibilities:**
- Directory structure initialization
- Artifact serialization/deserialization
- Path resolution and validation
- Cleanup policies for retention

---

### 4.7. Frontend: Next.js Application

**Name:** Resume Structure Reconstruction UI

**Description:**
Modern web-based interface for visualizing, debugging, and analyzing PDF resume parsing results. Built with Next.js 15, React 19, and Tailwind CSS. Integrates PDF.js for PDF visualization and custom overlay system for geometric annotation.

**Technologies:**
- **Framework**: Next.js 15.3.2
- **UI Library**: React 19.0.0
- **Styling**: Tailwind CSS 3.4.17
- **PDF Rendering**: PDF.js 4.10.38
- **Language**: TypeScript 5.8.3
- **Build System**: Next.js built-in (Webpack)

**Port:** `3000`

---

### 4.8. Frontend: Component Architecture

#### Root Layout (`app/layout.tsx`)
- Providers initialization
- Global style injection
- Navigation shell

#### Main Page (`app/page.tsx`)
- Entry point → VisualizationShell component

#### Pages (Modular Routes)
```
app/
├── debug/              # Main debug dashboard
├── artifacts/          # Artifact browser and detail views
├── traces/             # Interactive trace viewer
├── failures/           # Failure analysis dashboard
└── replay/             # Replay system controls
```

#### Component Organization

| Component | Purpose | Location |
|-----------|---------|----------|
| **VisualizationShell** | Main container and routing | components/ |
| **Dashboard** | Overview and quick stats | components/dashboard/ |
| **ArtifactBrowser** | List and detail views for artifacts | components/artifact-browser/ |
| **TraceViewer** | Interactive timeline and event inspector | components/trace-viewer/ |
| **FailureAnalyzer** | Failure categorization and details | components/failure-analyzer/ |
| **ReplaySystem** | Replay controls and stage selector | components/replay-system/ |
| **GeometryOverlay** | PDF.js overlay for bbox visualization | components/ |
| **PDFRenderer** | PDF document rendering | components/ |

---

### 4.9. Frontend: Data Flow

```
┌─────────────────────────────────────────────────────┐
│  Browser Window (localhost:3000)                    │
├─────────────────────────────────────────────────────┤
│                                                     │
│  User Interaction                                   │
│  ├── Upload PDF via Dashboard                      │
│  ├── Browse Artifacts                              │
│  ├── View Traces                                   │
│  ├── Analyze Failures                              │
│  └── Trigger Replay                                │
│                                                     │
│         │                                           │
│         ▼                                           │
│  API Client (Fetch/Axios)                          │
│  ├── POST /api/process (Upload)                    │
│  ├── GET /api/artifacts (List)                     │
│  ├── GET /api/traces (Query)                       │
│  ├── POST /api/replay (Execute)                    │
│  └── GET /api/geometry/transform                   │
│                                                     │
│         │                                           │
│         ▼                                           │
│  FastAPI Backend (localhost:8000)                  │
│  ├── Process PDF                                   │
│  ├── Store Artifacts                               │
│  ├── Return Results                                │
│  └── Execute Replay                                │
│                                                     │
│         │                                           │
│         ▼                                           │
│  React State Management                            │
│  ├── Store API responses                           │
│  ├── Track UI state                                │
│  └── Manage component visibility                   │
│                                                     │
│         │                                           │
│         ▼                                           │
│  Component Rendering                               │
│  ├── Visualize extracted text                      │
│  ├── Display traces and events                     │
│  ├── Render failure details                        │
│  └── Show geometry overlays                        │
│                                                     │
└─────────────────────────────────────────────────────┘
```

---

## 5. Data Stores & Artifacts

### 5.1. Artifact Storage (Filesystem)

**Type:** Filesystem-based artifact repository

**Default Location:** `~/.resume-artifact-store/` (configurable via `RESUME_STORAGE_ROOT` env var)

**Artifact Categories:**

1. **Raw Artifacts**
   - **Purpose**: Unprocessed PDF extraction outputs
   - **Content**: Spans, bounding boxes, font metrics
   - **Format**: JSON
   - **Size**: 100KB - 5MB per document

2. **Normalized Artifacts**
   - **Purpose**: Staged pipeline outputs (one per stage)
   - **Content**: Document transformations (spans → sections → entries)
   - **Format**: JSON
   - **Naming**: `document_01.json` through `document_10.json`

3. **Trace Artifacts**
   - **Purpose**: Complete event log of pipeline execution
   - **Content**: Event records with timestamps and state
   - **Format**: JSON Lines (JSONL) or single JSON object
   - **Size**: 50KB - 500KB

4. **Overlay Artifacts**
   - **Purpose**: Visualization metadata (geometry overlays, annotations)
   - **Content**: Bbox coordinates, annotations, semantic markers
   - **Format**: JSON
   - **Purpose**: Enable frontend visualization

### 5.2. Trace Model

```python
class ParseTrace(BaseModel):
    trace_id: str
    run_id: str
    document_id: str
    timestamp_start: datetime
    timestamp_end: datetime
    events: list[TraceEvent]
    
class TraceEvent(BaseModel):
    event_id: str
    stage: str                      # Pipeline stage name
    event_type: str                 # "START", "PROCESS", "ERROR", "CHECKPOINT"
    timestamp: datetime
    message: str
    metadata: dict[str, Any]        # Stage-specific context
    state_checksum: str             # Document state hash
```

### 5.3. Storage Configuration

```python
# backend/core/config.py
class Settings(BaseSettings):
    storage_root: Path = Field(
        default_factory=lambda: Path.home() / "resume-artifact-store"
    )
    artifact_retention_days: int = 7  # Auto-cleanup older artifacts
    background_job_limit: int = 4     # Max concurrent processing jobs
```

**Environment Variables:**
- `RESUME_STORAGE_ROOT`: Override artifact storage directory
- `RESUME_ARTIFACT_RETENTION_DAYS`: Artifact retention window
- `RESUME_BACKGROUND_JOB_LIMIT`: Concurrent job limit

---

## 6. External Integrations

**Third-Party Services:** None in current implementation

**Library Dependencies:**

| Library | Purpose | Version | Usage |
|---------|---------|---------|-------|
| **PyMuPDF** | PDF parsing & geometry extraction | 1.24+ | `backend/core/extraction/` |
| **FastAPI** | REST API framework | 0.115+ | `backend/api/` |
| **Pydantic** | Data validation | 2.7+ | Data models throughout |
| **Uvicorn** | ASGI server | 0.30+ | Development & deployment |
| **Next.js** | Frontend framework | 15.3.2+ | UI generation & routing |
| **React** | UI library | 19.0.0+ | Component rendering |
| **PDF.js** | Browser PDF rendering | 4.10.38+ | Frontend PDF display |
| **Tailwind CSS** | Utility CSS framework | 3.4.17+ | Frontend styling |

**No Remote APIs** - This version operates standalone with local filesystem storage.

---

## 7. Deployment & Infrastructure

### 7.1. Local Development Setup

**Prerequisites:**
- Python 3.12+
- Node.js 20+
- pip or uv (Python package manager)
- npm (Node.js package manager)

**Installation Steps:**

```bash
# 1. Clone repository
git clone <repo-url>
cd resume-section-classification

# 2. Backend setup
uv sync
# OR: pip install -e ".[dev]"

# 3. Frontend setup
npm install

# 4. Verify versions
python --version        # >= 3.12
node --version         # >= 20
npm --version          # >= 9
```

**Start Backend (Terminal 1):**
```bash
source .venv/bin/activate
uvicorn backend.api.app:app --reload
# Backend available at http://localhost:8000
# API docs at http://localhost:8000/docs
```

**Start Frontend (Terminal 2):**
```bash
npm run dev
# Frontend available at http://localhost:3000
```

### 7.2. Production Deployment Considerations

**Backend Deployment Options:**

1. **Docker Container**
   - Build image from `backend/Dockerfile`
   - Push to container registry
   - Run on Cloud Run, ECS, or Kubernetes

2. **Traditional Server (AWS EC2, DigitalOcean, etc.)**
   ```bash
   # Install Python 3.12+
   # Clone repo and setup
   gunicorn -w 4 -b 0.0.0.0:8000 backend.api.app:app
   ```

3. **Serverless (AWS Lambda, Google Cloud Functions)**
   - Requires wrapper for FastAPI
   - Stateless operations recommended
   - Artifact storage via S3/Cloud Storage

**Frontend Deployment Options:**

1. **Vercel (Recommended for Next.js)**
   - Automatic deployments from git
   - Edge function support
   - CDN distribution

2. **Netlify**
   - Static export or SSR
   - Form handling and functions

3. **Traditional Server**
   ```bash
   npm run build
   npm start
   ```

### 7.3. Infrastructure Requirements

**Minimum:** 
- 2 vCPU, 4GB RAM, 10GB storage for backend
- Separate frontend server or CDN

**Recommended:**
- Backend: 4 vCPU, 8GB RAM, 50GB storage (artifact growth)
- Frontend: Static hosting + CDN
- Load balancer for high availability

**Storage:**
- Artifact storage: Filesystem or S3 (~100MB-1GB per 1000 resumes)
- Logs: CloudWatch/ELK (retention: 7+ days)
- Database: None required (stateless design)

### 7.4. CI/CD Pipeline

**Current Status:** GitHub workflow files present but not detailed in structure

**Recommended Setup:**
```yaml
# .github/workflows/ci.yml
name: CI
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Backend Tests
        run: |
          python -m pytest backend/tests/ -v --cov
      - name: Frontend Tests
        run: |
          npm run lint && npm run test
      - name: Build Check
        run: |
          npm run build
```

### 7.5. Monitoring & Logging

**Backend Monitoring:**
- Health checks: `GET /api/health` (every 30 seconds)
- Metrics: Response time, error rate, artifact storage usage
- Logs: Uvicorn + FastAPI access logs + application debug logs

**Frontend Monitoring:**
- Browser console errors
- Performance metrics (Core Web Vitals)
- User session tracking

**Recommended Tools:**
- **Logging**: ELK Stack, Datadog, or CloudWatch
- **Metrics**: Prometheus + Grafana
- **APM**: New Relic or DataDog
- **Error Tracking**: Sentry

---

## 8. Security Considerations

### 8.1. Authentication & Authorization

**Current Status:** No authentication in v1

**Recommended for Production:**
- **API Authentication**: JWT (JSON Web Tokens) or OAuth2
  ```python
  # Example: JWT middleware for FastAPI
  from fastapi.security import HTTPBearer
  
  security = HTTPBearer()
  
  @app.get("/api/protected")
  async def protected_route(credentials = Depends(security)):
      # Validate JWT token
      pass
  ```

- **Frontend Auth**: Session cookies or localStorage tokens

- **Authorization Levels**:
  - VIEWER: Read-only access to artifacts and traces
  - PROCESSOR: Can upload PDFs and trigger processing
  - ADMIN: Full access including replay and validation

### 8.2. Data Encryption

**In Transit:**
- HTTPS/TLS 1.3+ for all API communication
- Configure in reverse proxy (nginx) or cloud provider

**At Rest:**
- Artifact storage: File system permissions or encrypted volumes
- Future: AES-256 encryption for sensitive artifact data

### 8.3. Input Validation

**Current Protections:**
- Pydantic models enforce strict type checking
- File upload size limits (configurable)
- PDF parsing sandbox via PyMuPDF

**Recommended Additions:**
- Rate limiting on `/api/process` endpoint (5 req/min per IP)
- Request size limits (e.g., 50MB max file size)
- Malware scanning for uploaded PDFs

### 8.4. Error Handling & Information Disclosure

**Guidelines:**
- Log detailed errors server-side only
- Return generic error messages to client (hide stack traces)
- Sanitize artifact output before serving to frontend

**Example:**
```python
# ✓ Good: Generic client error
{"error": "Processing failed", "error_code": "EXTRACTION_ERROR"}

# ✗ Bad: Exposed internals
{"error": "PyMuPDF failed: libpdf error at page 5"}
```

### 8.5. Dependency Security

**Current Practice:**
- `pyproject.toml` pins versions
- `uv.lock` locks all transitive dependencies

**Recommended:**
- Regular `npm audit` and `pip audit` checks
- Automated CVE scanning (Dependabot, Snyk)
- Update policy: Critical fixes within 48 hours

### 8.6. API Security

**CORS Configuration:**
```python
# backend/api/app.py - Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Production: whitelist domains
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

---

## 9. Development & Testing Environment

### 9.1. Local Setup Instructions

**Step 1: Clone & Environment Setup**
```bash
git clone <repo-url>
cd resume-section-classification
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

**Step 2: Install Dependencies**
```bash
# Python backend
uv sync

# Node.js frontend
npm install
```

**Step 3: Run Development Servers**
```bash
# Terminal 1: Backend
uvicorn backend.api.app:app --reload --port 8000

# Terminal 2: Frontend
npm run dev
```

**Step 4: Access Application**
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs
- Frontend: http://localhost:3000

---

### 9.2. Testing Frameworks & Practices

**Python Backend Testing:**

| Tool | Purpose |
|------|---------|
| **pytest** | Test runner and framework |
| **pytest-cov** | Coverage reporting |
| **httpx** | HTTP client for API testing |

**Test Structure:**
```
backend/tests/
├── test_extraction.py        # Extraction pipeline tests
├── test_debugging.py         # Debugging infrastructure tests
├── test_pipeline.py          # End-to-end pipeline tests
├── test_storage.py           # Artifact storage tests
└── conftest.py               # Shared fixtures
```

**Running Tests:**
```bash
# Run all tests
pytest backend/tests/ -v

# Run with coverage
pytest backend/tests/ --cov=backend --cov-report=html

# Run specific test
pytest backend/tests/test_extraction.py::test_pdf_parsing -v

# Run debugging tests
pytest backend/tests/test_debugging.py -v
```

**Frontend Testing:**

Currently no formal test suite. Recommended additions:
- **Jest** for unit tests
- **Playwright** for E2E tests
- **React Testing Library** for component testing

---

### 9.3. Code Quality Tools

**Python:**
- **Black**: Code formatter (not currently integrated)
- **Ruff**: Fast Python linter
- **MyPy**: Static type checker (with Pydantic)

**TypeScript/JavaScript:**
- **ESLint**: Linting (`npm run lint`)
- **Prettier**: Code formatter (not currently integrated)
- **TypeScript Compiler**: Type checking

**Pre-Commit Hooks (Recommended):**
```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer

  - repo: https://github.com/psf/black
    rev: 23.0.0
    hooks:
      - id: black

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.0.270
    hooks:
      - id: ruff
```

---

### 9.4. Development Workflows

**Feature Development Workflow:**
1. Create feature branch: `git checkout -b feature/your-feature`
2. Implement changes with tests
3. Run full test suite: `pytest backend/tests/ -v`
4. Lint code: `ruff check backend/`
5. Commit & push: `git push origin feature/your-feature`
6. Create Pull Request for review

**Debugging Workflow:**
1. Enable FastAPI debug mode: `app = FastAPI(..., debug=True)`
2. Use Uvicorn auto-reload: `uvicorn backend.api.app:app --reload`
3. Add breakpoints: `import pdb; pdb.set_trace()`
4. Inspect artifacts: Browse `~/.resume-artifact-store/`
5. View traces: Access `/traces` route on frontend
6. Replay from artifacts: Use `/replay` API

---

## 10. Data Flow & Processing Pipeline

### 10.1. Complete Processing Workflow

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. USER UPLOADS PDF                                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Frontend: File input → API: POST /api/process (multipart)     │
│         │                                                        │
│         └──→ Backend receives PDF bytes                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. INITIALIZE PROCESSING                                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  • Generate unique run_id                                       │
│  • Create PipelineContext                                       │
│  • Initialize storage directories                               │
│  • Record parser version                                        │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. EXTRACTION STAGE                                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  PyMuPDF processes PDF:                                         │
│  ├── Read page dimensions                                       │
│  ├── Extract text chunks with positions                         │
│  ├── Capture font metrics (name, size, color)                  │
│  ├── Preserve bounding box geometry (PDF_SPACE)                │
│  └── Normalize coordinates to [0, 1] range                      │
│                                                                 │
│  Output: RawDocument with Span[] collection                    │
│  Storage: ~/resume-artifact-store/run-{id}/artifacts/raw/      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4-10. MULTI-STAGE RECONSTRUCTION PIPELINE                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Stage 2: Fragmentation   (Spans → Fragments)                  │
│  Stage 3: Normalization   (Clean/standardize)                  │
│  Stage 4: Local Grouping  (Group related items)                │
│  Stage 5: Heading Detection (Find section headers)             │
│  Stage 6: Section Assembly (Build section entries)             │
│  Stage 7: Layout Topology (Analyze macro structure)            │
│  Stage 8: Reading Order (Establish flow)                       │
│  Stage 9: Entry Assembly (Complete construction)               │
│  Stage 10: Ownership (Assign sections)                         │
│                                                                 │
│  Each stage:                                                    │
│  ├── Receives document from previous stage                      │
│  ├── Executes transformations                                   │
│  ├── Records trace events                                       │
│  ├── Emits checksums for determinism                           │
│  └── Saves output artifact                                      │
│                                                                 │
│  Output: ReconstructedDocument with classified sections         │
│  Storage: ~/resume-artifact-store/run-{id}/artifacts/normalized/│
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. PERSIST RESULTS                                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  • Save final Document to artifacts/normalized/                │
│  • Save complete ParseTrace to artifacts/traces/               │
│  • Generate geometry overlays to artifacts/overlays/           │
│  • Record run metadata (duration, errors, checksums)           │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 6. RETURN RESULT TO FRONTEND                                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  API Response:                                                  │
│  {                                                              │
│    "run_id": "run_abc123",                                      │
│    "status": "SUCCESS",                                         │
│    "duration_ms": 2847,                                         │
│    "document": { sections[], spans[] },                         │
│    "traces": { events[] },                                      │
│    "artifact_ids": { raw_id, normalized_id, traces_id }        │
│  }                                                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ 7. FRONTEND VISUALIZATION                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  React components:                                              │
│  ├── Parse and render extracted sections                        │
│  ├── Overlay geometry on PDF.js canvas                         │
│  ├── Display event timeline from traces                         │
│  ├── Show classification confidence                             │
│  └── Provide drill-down into failures                           │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 10.2. Error Flow

```
Processing Error at any stage:
        │
        ▼
Catch exception, classify into FailureTaxonomy:
├── EXTRACTION_ERROR (PDF parsing issue)
├── STRUCTURAL_AMBIGUITY (can't resolve structure)
├── GEOMETRY_VIOLATION (coordinate transform failed)
├── VALIDATION_FAILURE (data contract broken)
└── EXTERNAL_DEPENDENCY_ERROR (system error)
        │
        ▼
Create FailureRecord:
{
  stage: "stage_5_heading_detection",
  error_type: "STRUCTURAL_AMBIGUITY",
  message: "Unable to resolve conflicting headings",
  suggestions: ["Manual review", "Adjust thresholds"],
  stacktrace: "..."
}
        │
        ▼
Save to artifacts/failures/ for later analysis
        │
        ▼
Return error response to frontend:
{
  "status": "ERROR",
  "failure_category": "STRUCTURAL_AMBIGUITY",
  "message": "Unable to resolve conflicting headings",
  "artifact_id": "failure_xyz789"
}
```

---

## 11. Debugging & Traceability Infrastructure

### 11.1. Trace Recording

Every pipeline execution generates comprehensive trace logs:

```python
class ParseTrace(BaseModel):
    trace_id: str
    run_id: str
    document_id: str
    timestamp_start: datetime
    timestamp_end: datetime
    events: list[TraceEvent]

class TraceEvent(BaseModel):
    event_id: str
    stage: str                # "extraction", "fragmentation", etc.
    event_type: str          # "START", "PROCESS", "CHECKPOINT", "ERROR"
    timestamp: datetime
    message: str
    metadata: dict[str, Any]
    state_checksum: str      # SHA256 of document state
```

**Trace Events Captured:**
- Stage initialization
- Document transformations
- Validation checks
- Geometry transformations
- Classification decisions
- Error conditions
- Timing information

### 11.2. Determinism Validation

Ensure identical inputs always produce identical outputs:

```python
# Validate reproducibility
response = POST /api/validate
{
  "artifact_id": "run_abc123",
  "num_runs": 5
}

Returns:
{
  "determinism_report": {
    "all_identical": true,
    "checksums": ["hash1", "hash1", "hash1", "hash1", "hash1"],
    "stage_stability": {
      "extraction": true,
      "fragmentation": true,
      ...
      "ownership": true
    },
    "variance_percentage": 0.0
  }
}
```

### 11.3. Replay System

Re-execute pipeline from saved artifacts for debugging:

```python
# Start replay from specific stage
response = POST /api/replay
{
  "artifact_id": "run_abc123",
  "start_stage": "local_grouping",
  "end_stage": "heading_detection"
}

Returns:
{
  "session_id": "replay_xyz789",
  "status": "RUNNING"
}

# Poll for completion
GET /api/replay/replay_xyz789

Returns:
{
  "status": "COMPLETE",
  "original_output": { ... },
  "replayed_output": { ... },
  "determinism_report": { ... }
}
```

### 11.4. Artifact Browser API

```python
# List all artifacts
GET /api/artifacts?kind=normalized

Response:
{
  "artifacts": [
    {
      "name": "document_01.json",
      "kind": "normalized",
      "size_bytes": 145820,
      "path": "/run-abc123/artifacts/normalized/document_01.json",
      "created_at": 1234567890.0
    },
    ...
  ],
  "total_count": 47
}

# Retrieve specific artifact
GET /api/artifacts/doc-abc123

Response: JSON artifact content
```

### 11.5. Failure Analysis

Detailed breakdown of classification failures:

```python
GET /api/failures?run_id=run_abc123

Response:
{
  "failures": [
    {
      "failure_id": "fail_001",
      "run_id": "run_abc123",
      "stage": "heading_detection",
      "category": "STRUCTURAL_AMBIGUITY",
      "severity": "HIGH",
      "message": "Multiple conflicting headings detected",
      "affected_spans": ["span_001", "span_002", ...],
      "suggestions": [
        "Manual review and disambiguation",
        "Adjust heading detection threshold"
      ],
      "timestamp": "2026-05-22T10:30:45Z"
    }
  ]
}
```

---

## 12. Future Considerations

### 12.1. Known Technical Debt

1. **Frontend Testing**
   - No unit/E2E tests currently
   - Recommended: Jest + React Testing Library + Playwright

2. **Authentication & Authorization**
   - v1 is unsecured
   - Implement JWT + RBAC for production

3. **Database Integration**
   - Currently filesystem-based
   - Consider PostgreSQL for metadata indexing

4. **Semantic Pipeline**
   - Foundation in `backend/semantic/` (incomplete)
   - Deep learning for better section classification

5. **Performance Optimization**
   - Parallel stage execution (currently sequential)
   - Caching of intermediate results

### 12.2. Planned Major Features

1. **Batch Processing**
   - Async queue for multiple PDF uploads
   - Job status tracking and webhooks

2. **Machine Learning Integration**
   - Custom model training for organization-specific resume styles
   - Active learning feedback loop

3. **Export Formats**
   - JSON, XML, CSV export of structured data
   - Custom template support

4. **Multi-Language Support**
   - Extend parsing to non-English resumes
   - Language detection and handling

5. **API Versioning**
   - Semantic versioning for backward compatibility
   - Deprecation policies

### 12.3. Architectural Evolution

1. **Microservices**
   - Extract extraction, processing, and debugging into separate services
   - Event-driven communication (e.g., Kafka)

2. **Distributed Processing**
   - Kubernetes deployment
   - Horizontal scaling for high throughput

3. **Advanced Caching**
   - Redis for frequently accessed artifacts
   - LRU policy with configurable retention

4. **Real-Time Updates**
   - WebSocket support for live processing feedback
   - Server-sent events (SSE) for trace streaming

---

## 13. Glossary & Acronyms

| Term/Acronym | Definition | Context |
|--------------|-----------|---------|
| **PDF** | Portable Document Format | Document type being parsed |
| **PyMuPDF (fitz)** | Python library for PDF processing | PDF extraction engine |
| **Span** | Individual text element with geometry | Core data unit extracted from PDF |
| **BoundingBox** | Rectangle coordinates (x0, y0, x1, y1) | Geometric position of content |
| **ParseTrace** | Complete event log of pipeline execution | Debugging artifact |
| **Determinism** | Same input always produces same output | Key design principle |
| **Pipeline Stage** | Single transformation step in reconstruction | Processing unit |
| **Artifact** | Serialized output of pipeline execution | Stored debugging data |
| **Trace Event** | Single recorded event in processing timeline | Debugging detail |
| **SectionType** | Classification category (Education, Skills, etc.) | Resume section classification |
| **CoordinateSpace** | Coordinate system (PDF, Normalized, Viewport, Canvas, DOM) | Geometry transformation concept |
| **FlowRegime** | Macro document structure pattern | Layout analysis concept |
| **Replay** | Re-execution of pipeline from saved artifacts | Debugging feature |
| **Determinism Report** | Multi-run comparison validation | Debugging output |
| **Failure Taxonomy** | 5-category classification of processing failures | Error handling framework |
| **FastAPI** | Python REST framework | Backend framework |
| **Next.js** | React framework for production | Frontend framework |
| **Uvicorn** | ASGI server for Python | Backend server |
| **PDF.js** | Browser-based PDF rendering library | Frontend PDF display |
| **Tailwind CSS** | Utility-first CSS framework | Frontend styling |
| **Pydantic** | Python data validation library | Data modeling |
| **CRUD** | Create, Read, Update, Delete operations | API operations |
| **REST** | Representational State Transfer | API architecture style |
| **API** | Application Programming Interface | Backend interface |
| **UI** | User Interface | Frontend presentation layer |
| **ISR** | (See project docs for context-specific acronyms) | Used in `SEMANTIC_ISR_SUMMARY.md` |
| **ADR** | Architecture Decision Record | Documentation in `docs/adr/` |

---

## Document Metadata

**Version:** 1.0.0
**Last Updated:** 2026-05-22
**Maintained By:** Resume Structure Reconstruction Team
**Status:** Living Document (Update as architecture evolves)

---

## Related Documents

- [SETUP.md](SETUP.md) - Detailed installation and configuration
- [QUICKSTART.md](QUICKSTART.md) - Quick start guide for new developers
- [README.md](README.md) - Project overview and features
- [docs/DEBUGGING.md](docs/DEBUGGING.md) - Detailed debugging guide
- [docs/IMPLEMENTATION_ROADMAP.md](docs/IMPLEMENTATION_ROADMAP.md) - Development roadmap
- [.github/copilot-instructions.md](.github/copilot-instructions.md) - AI development guidelines

