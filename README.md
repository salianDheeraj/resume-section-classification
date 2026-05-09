# Resume Structure Reconstruction Engine

Backend foundation for deterministic resume structure reconstruction with complete debugging and replay infrastructure.

## Features

- **Extraction Pipeline**: PyMuPDF-based PDF parsing with geometry preservation
- **Deterministic Processing**: Parser fingerprinting ensures reproducible outputs
- **Full Traceability**: ParseTrace model tracks all pipeline events
- **Debugging Infrastructure**:
  - Failure taxonomy (5 classified failure types)
  - Replay system (re-run stages from artifacts)
  - Deterministic validation (multi-run comparison)
  - Snapshot system (before/after comparison)
  - REST API for all debugging operations
  - Web-based UI for visualization and analysis

## Quick Start

### Prerequisites

- **Python 3.12+** (for backend)
- **Node.js 20+** (for frontend)
- **pip** or **uv** (Python package manager)
- **npm** (Node package manager)

### Installation

#### 1. Backend Setup

```bash
# Install Python dependencies
uv sync
# OR using pip:
# pip install -e ".[dev]"

# Activate virtual environment (if using venv)
source .venv/bin/activate
```

#### 2. Frontend Setup

```bash
# Install Node dependencies
npm install
```

### Running the Project

#### Start Backend Server

```bash
# Terminal 1: Backend
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
uvicorn backend.api.app:app --reload
```

The backend API will be available at: **http://localhost:8000**
- API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/health

#### Start Frontend Server

```bash
# Terminal 2: Frontend
cd /home/dheeraj/resume-section-classification-v2
npm run dev
```

The frontend will be available at: **http://localhost:3000**

### Running Tests

```bash
# Run all tests
pytest backend/tests/ -v

# Run only debugging tests
pytest backend/tests/test_debugging.py -v

# Run with coverage
pytest backend/tests/ --cov=backend
```

### Frontend Access

Once both servers are running, navigate to:

| Tool | URL |
|------|-----|
| **Dashboard** | http://localhost:3000/debug |
| **Artifact Browser** | http://localhost:3000/artifacts |
| **Trace Viewer** | http://localhost:3000/traces |
| **Failure Analysis** | http://localhost:3000/failures |
| **Replay System** | http://localhost:3000/replay |

## Development

### Project Structure

```
.
├── backend/                    # Python FastAPI backend
│   ├── api/                   # REST API routes
│   ├── core/                  # Core pipeline logic
│   │   ├── extraction/        # PDF extraction
│   │   ├── normalization/     # Geometry normalization
│   │   ├── reading_graph/     # Reading order
│   │   ├── grouping/          # Region formation
│   │   └── debugging/         # Debugging infrastructure
│   ├── models/                # Pydantic data models
│   ├── storage/               # Artifact storage
│   └── tests/                 # Unit tests
├── app/                        # Next.js frontend (React/TypeScript)
│   ├── debug/                 # Debugging dashboard
│   ├── artifacts/             # Artifact browser
│   ├── traces/                # Trace viewer
│   ├── failures/              # Failure analysis
│   ├── replay/                # Replay system
│   └── components/            # Shared components
├── pyproject.toml             # Python project config
├── package.json               # Node project config
└── README.md                  # This file
```

### Making Changes

1. **Backend Changes**: Edit files in `backend/`, tests update automatically
2. **Frontend Changes**: Edit files in `app/`, Next.js hot-reloads automatically
3. **Run Tests**: After backend changes, run tests to verify

```bash
pytest backend/tests/ -v
```

## API Documentation

### REST Endpoints

Base URL: `http://localhost:8000/api`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Backend health check |
| GET | `/debug/artifacts` | List artifacts |
| GET | `/debug/artifacts/{name}` | Get artifact content |
| GET | `/debug/traces` | List execution traces |
| POST | `/debug/replay` | Re-run a pipeline stage |
| POST | `/debug/validate` | Run validation tests |
| GET | `/debug/failures/{document_id}` | Analyze document failures |
| GET | `/debug/health` | Debugging subsystem health |

See [Debugging Guide](DEBUGGING.md) for full API details and examples.

## Documentation

- [Setup Guide](SETUP.md) - Detailed step-by-step setup instructions
- **[WSL Setup Guide](WSL_SETUP.md)** - If you're using Windows Subsystem for Linux (WSL2)
- [Debugging Guide](DEBUGGING.md) - Complete guide to debugging and replay system
- [Implementation Summary](IMPLEMENTATION_SUMMARY.md) - Overview of features built
- [File Manifest](FILE_MANIFEST.md) - Complete file inventory

## Quick Links

- **Debugging Dashboard**: `/debug` - Central hub for all debugging tools
- **Artifact Browser**: `/artifacts` - Browse intermediate artifacts
- **Trace Viewer**: `/traces` - Inspect pipeline execution traces
- **Failure Analysis**: `/failures` - Analyze parsing failures
- **Replay System**: `/replay` - Re-run stages from artifacts

## Troubleshooting

### Backend Issues

**Module import errors**
```bash
# Ensure virtual environment is activated
source .venv/bin/activate

# Reinstall dependencies
uv sync --reinstall
```

**Port already in use**
```bash
# Run on different port
uvicorn backend.api.app:app --reload --port 8001
```

### Frontend Issues

**npm dependencies missing**
```bash
rm -rf node_modules package-lock.json
npm install
```

**Port 3000 already in use**
```bash
# Run on different port
npm run dev -- -p 3001
```

### Tests Failing

**Virtual environment not activated**
```bash
source .venv/bin/activate
pytest backend/tests/ -v
```

**Artifacts directory missing**
```bash
# Tests will create this automatically, but if issues:
mkdir -p artifacts/{raw,normalized,traces,overlays}
```

## Contributing

1. Follow the [Copilot Engineering Instructions](.github/copilot-instructions.md)
2. Write clean, modular, readable code
3. Add tests for new features
4. Run full test suite before submitting changes

## License

[Add license information here]