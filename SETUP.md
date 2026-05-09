# Setup Guide - Resume Structure Reconstruction Engine

Complete step-by-step instructions for setting up and running the project locally.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (5 minutes)](#quick-start-5-minutes)
3. [Detailed Setup](#detailed-setup)
4. [Running the Project](#running-the-project)
5. [Development Workflow](#development-workflow)
6. [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

- **OS**: Linux, macOS, or Windows (WSL2)
- **Python**: 3.12 or later
- **Node.js**: 20 or later
- **npm**: 10 or later (comes with Node.js)

### Verify Installation

```bash
# Check Python version
python3 --version
# Output should be: Python 3.12.x or later

# Check Node.js version
node --version
# Output should be: v20.x or later

# Check npm version
npm --version
# Output should be: 10.x or later
```

If you don't have these installed, follow the [installation section](#installing-prerequisites) below.

## Quick Start (5 minutes)

For experienced developers, here's the fastest way to get running:

```bash
# 1. Clone/navigate to project directory
cd /home/dheeraj/resume-section-classification-v2

# 2. Setup Python backend
source .venv/bin/activate  # or: uv sync && source .venv/bin/activate
pip install -e ".[dev]"    # or: uv sync

# 3. Setup Node frontend
npm install

# 4. Start backend (Terminal 1)
uvicorn backend.api.app:app --reload

# 5. Start frontend (Terminal 2)
npm run dev

# 6. Open browser to http://localhost:3000
```

Done! Both servers should be running.

## Detailed Setup

### Installing Prerequisites

#### macOS

Using Homebrew:

```bash
# Install Python 3.12
brew install python@3.12

# Install Node.js (includes npm)
brew install node
```

#### Ubuntu/Debian

```bash
# Update package manager
sudo apt update && sudo apt upgrade

# Install Python 3.12
sudo apt install python3.12 python3.12-venv python3-pip

# Install Node.js
sudo apt install nodejs npm
```

#### Windows / WSL2

```bash
# In WSL2 terminal, follow Ubuntu/Debian instructions above
sudo apt update && sudo apt upgrade
sudo apt install python3.12 python3.12-venv python3-pip nodejs npm
```

### Step 1: Clone/Navigate to Project

```bash
# Navigate to project directory
cd /home/dheeraj/resume-section-classification-v2

# Verify you're in the right place
ls -la
# Should see: backend/, app/, package.json, pyproject.toml, etc.
```

### Step 2: Setup Python Backend

#### Option A: Using `uv` (Recommended)

```bash
# Install uv if not already installed
pip install uv

# Install dependencies with uv
uv sync

# Activate virtual environment
source .venv/bin/activate
```

#### Option B: Using pip and venv

```bash
# Create virtual environment
python3.12 -m venv .venv

# Activate virtual environment
source .venv/bin/activate
# On Windows WSL: source .venv/bin/activate
# On Windows PowerShell: .\.venv\Scripts\Activate.ps1

# Install dependencies with dev tools
pip install -e ".[dev]"
```

#### Verify Backend Setup

```bash
# Check that packages are installed
pip list | grep -E "fastapi|pydantic|pymupdf|uvicorn"

# Should output packages like:
# fastapi-0.115.0
# pydantic-2.7.0
# pymupdf-1.24.0
# uvicorn-0.30.0
```

### Step 3: Setup Node Frontend

```bash
# Make sure you're in the project root
cd /home/dheeraj/resume-section-classification-v2

# Install dependencies
npm install

# Verify installation
npm list next react react-dom
```

## Running the Project

### Architecture Overview

The project consists of two separate servers:

```
┌─────────────────────────────────────┐
│   Frontend (Next.js/React)          │
│   http://localhost:3000             │
│                                     │
│  - Debugging Dashboard              │
│  - Artifact Browser                 │
│  - Trace Viewer                     │
│  - Failure Analysis                 │
│  - Replay System                    │
└──────────────────┬──────────────────┘
                   │ API Calls
                   ↓
┌─────────────────────────────────────┐
│   Backend (FastAPI)                 │
│   http://localhost:8000             │
│                                     │
│  - PDF Extraction Pipeline          │
│  - Debugging Infrastructure         │
│  - Artifact Storage & Retrieval     │
│  - Trace Management                 │
│  - Failure Analysis                 │
└─────────────────────────────────────┘
```

### Running Both Servers

You need **two terminal windows** running simultaneously.

#### Terminal 1: Backend Server

```bash
cd /home/dheeraj/resume-section-classification-v2

# Activate virtual environment
source .venv/bin/activate

# Start backend server
uvicorn backend.api.app:app --reload

# Output should show:
# Uvicorn running on http://127.0.0.1:8000
# Application startup complete
```

**Keep this terminal open while working.**

#### Terminal 2: Frontend Server

```bash
cd /home/dheeraj/resume-section-classification-v2

# Start frontend dev server
npm run dev

# Output should show:
# ▲ Next.js 15.3.2
# - Local:        http://localhost:3000
# ✓ Ready in 2.5s
```

**Keep this terminal open while working.**

#### Terminal 3 (Optional): Running Tests

While the servers are running, you can run tests in a third terminal:

```bash
cd /home/dheeraj/resume-section-classification-v2

# Activate virtual environment
source .venv/bin/activate

# Run tests
pytest backend/tests/ -v
```

### Accessing the Application

Once both servers are running:

1. **Open browser**: http://localhost:3000
2. **Dashboard**: http://localhost:3000/debug
3. **Artifact Browser**: http://localhost:3000/artifacts
4. **Trace Viewer**: http://localhost:3000/traces
5. **Failure Analysis**: http://localhost:3000/failures
6. **Replay System**: http://localhost:3000/replay

### API Documentation

The backend provides auto-generated API docs:

- **Interactive Docs**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## Development Workflow

### Making Backend Changes

```bash
# 1. Edit files in backend/ directory
# 2. Backend auto-reloads due to --reload flag
# 3. Run tests to verify
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
pytest backend/tests/test_debugging.py -v
```

### Making Frontend Changes

```bash
# 1. Edit files in app/ directory
# 2. Next.js automatically hot-reloads the browser
# 3. Changes appear instantly without page refresh
```

### Running Tests

```bash
# Ensure virtual environment is activated
source .venv/bin/activate

# Run all tests
pytest backend/tests/ -v

# Run specific test file
pytest backend/tests/test_debugging.py -v

# Run tests with coverage
pytest backend/tests/ --cov=backend --cov-report=html

# Run single test
pytest backend/tests/test_debugging.py::test_taxonomy_classification -v
```

### Code Style

Follow the [Copilot Engineering Instructions](.github/copilot-instructions.md):

- Clean, modular, readable code
- Avoid over-engineering
- Prefer simplicity
- Single responsibility per module
- Comprehensive docstrings

### Building for Production

#### Backend

```bash
source .venv/bin/activate

# The project can be deployed as-is with uvicorn
# For production, use a production ASGI server:
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker backend.api.app:app
```

#### Frontend

```bash
# Build Next.js application
npm run build

# Start production server
npm start
```

## Troubleshooting

### Python/Backend Issues

#### Error: "ModuleNotFoundError: No module named 'backend'"

**Solution**: Ensure virtual environment is activated and you're in project root

```bash
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
python -c "import backend; print('OK')"
```

#### Error: "python command not found"

**Solution**: Use python3 explicitly

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
```

#### Error: "Port 8000 already in use"

**Solution**: Either kill the process or use a different port

```bash
# Kill process on port 8000
lsof -ti:8000 | xargs kill -9

# OR use different port
uvicorn backend.api.app:app --reload --port 8001
```

#### Error: "uvicorn: command not found"

**Solution**: Reinstall uvicorn

```bash
source .venv/bin/activate
pip install uvicorn[standard]
which uvicorn
```

#### Tests failing with import errors

**Solution**: Ensure editable install

```bash
source .venv/bin/activate
pip install -e ".[dev]"
pytest backend/tests/ -v
```

### Node.js/Frontend Issues

#### Error: "npm: command not found"

**Solution**: Install Node.js and npm

```bash
# macOS
brew install node

# Ubuntu/Debian
sudo apt install nodejs npm

# Verify
node --version
npm --version
```

#### Error: "CMD.EXE was started with UNC paths are not supported" (WSL)

**Root Cause**: npm from Windows (not WSL native) is being used, causing path resolution issues

**Fix**: Use WSL native npm instead of Windows npm

```bash
# Step 1: Verify which npm is active
which npm
# If output shows: /mnt/c/Program Files/nodejs/npm  → WRONG (Windows version)
# If output shows: /usr/bin/npm                      → CORRECT (WSL version)

# Step 2: Install WSL native Node.js
sudo apt update
sudo apt install -y nodejs npm

# Step 3: Verify new npm is active
which npm
# Should now show: /usr/bin/npm

# Step 4: Clean and reinstall modules
rm -rf node_modules package-lock.json

# Step 5: Reinstall with correct npm
npm install

# Step 6: Run dev server
npm run dev
```

**Quick Fix** (if still having issues):

```bash
# Use WSL bash explicitly
bash -c "npm run dev"
```

#### Error: "Cannot find module 'next'"

**Solution**: Reinstall node_modules

```bash
rm -rf node_modules package-lock.json
npm install
```

#### Error: "Port 3000 already in use"

**Solution**: Use different port

```bash
npm run dev -- -p 3001
```

#### Error: "next command not found"

**Solution**: Use npx

```bash
npx next dev
# OR use npm script
npm run dev
```

### General Issues

#### Servers won't communicate

**Check**: Ensure backend is running and accessible

```bash
# From another terminal
curl http://localhost:8000/api/health

# Should return JSON response like:
# {"status":"ok","parser_version":"0.1.0","storage_root":"/path/to/artifacts"}
```

#### Changes not appearing

**Backend**: Check terminal for errors, server should auto-reload

**Frontend**: Check browser console (F12), server should auto-reload

#### Artifacts directory issues

```bash
# Ensure artifacts directory exists
mkdir -p artifacts/{raw,normalized,traces,overlays}

# Check permissions
ls -la artifacts/
```

### Getting Help

1. **Check logs**: Look at terminal output where servers are running
2. **Run tests**: `pytest backend/tests/ -v` to verify setup
3. **Check dependencies**: `pip list` and `npm list`
4. **Verify ports**: `lsof -i :8000` and `lsof -i :3000`

## Next Steps

After setup is complete:

1. **Explore the UI**: Visit http://localhost:3000/debug
2. **Read Documentation**: Check [DEBUGGING.md](DEBUGGING.md)
3. **Run Tests**: `pytest backend/tests/ -v`
4. **Make Changes**: Start editing backend or frontend code

## Environment Variables

Optional environment configuration in `.env` (create if needed):

```bash
# Backend environment
ENVIRONMENT=development
DEBUG=true
APP_NAME=Resume Structure Reconstruction Engine
STORAGE_ROOT=./artifacts

# Frontend .env.local (for Next.js)
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

## Advanced Setup

### Using Different Python Versions

```bash
# Install pyenv (macOS/Linux)
brew install pyenv

# Install Python 3.12
pyenv install 3.12.0

# Set local Python version
pyenv local 3.12.0

# Verify
python --version
```

### Development with VS Code

1. **Install Python extension**: ms-python.python
2. **Select interpreter**: Ctrl+Shift+P → Python: Select Interpreter → .venv
3. **Install Pylance**: ms-python.vscode-pylance
4. **Configure launch** (`.vscode/launch.json`):

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: FastAPI",
      "type": "python",
      "request": "launch",
      "module": "uvicorn",
      "args": ["backend.api.app:app", "--reload"],
      "jinja": true,
      "justMyCode": true
    }
  ]
}
```

## Performance Tips

- **Backend**: Running with `--reload` is slower; use in development only
- **Frontend**: Next.js caches builds; clear with `rm -rf .next`
- **Tests**: Run specific tests to save time: `pytest backend/tests/test_debugging.py -v`

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Next.js Documentation](https://nextjs.org/docs)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [PyMuPDF Documentation](https://pymupdf.readthedocs.io/)

---

**Status**: ✓ Complete  
**Last Updated**: 2026-05-07  
**Questions?** Check [README.md](README.md) or [DEBUGGING.md](DEBUGGING.md)
