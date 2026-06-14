# Quick Reference - Running the Project

> **WSL Users**: If using Windows Subsystem for Linux, see [WSL_SETUP.md](WSL_SETUP.md) for specific setup instructions to avoid npm/node path issues.

## One-Time Setup

```bash
cd /home/dheeraj/resume-section-classification-v2

# Backend
uv sync
source .venv/bin/activate

# Frontend
npm install
```

## Start Development

### Terminal 1: Backend
```bash
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
uvicorn backend.api.app:app --reload
```
→ Available at: **http://localhost:8000**

### Terminal 2: Frontend
```bash
cd /home/dheeraj/resume-section-classification-v2
npm run dev
```
→ Available at: **http://localhost:3000**

## Access the Application

| Tool | URL |
|------|-----|
| Dashboard | http://localhost:3000/debug |
| Artifact Browser | http://localhost:3000/artifacts |
| Trace Viewer | http://localhost:3000/traces |
| Failure Analysis | http://localhost:3000/failures |
| Replay System | http://localhost:3000/replay |
| **API Docs** | **http://localhost:8000/docs** |
| Health Check | http://localhost:8000/api/health |

## Common Commands

```bash
# Run all tests
pytest backend/tests/ -v

# Run debugging tests only
pytest backend/tests/test_debugging.py -v

# Run with coverage
pytest backend/tests/ --cov=backend

# Run single test
pytest backend/tests/test_debugging.py::test_taxonomy_classification -v
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Virtual env not activated | `source .venv/bin/activate` |
| Module not found | `pip install -e ".[dev]"` |
| Port 8000 in use | `uvicorn backend.api.app:app --port 8001` |
| Port 3000 in use | `npm run dev -- -p 3001` |
| npm modules missing | `rm -rf node_modules && npm install` |
| Tests failing | Verify venv activated: `which python` |
| WSL: UNC paths error (npm) | Run: `which npm` - should be `/usr/bin/npm` not `/mnt/c/...` |
| WSL: npm from Windows | Install native WSL npm: `sudo apt install nodejs npm` |

## Project URLs

```
Backend API:     http://localhost:8000
Backend Docs:    http://localhost:8000/docs
Frontend:        http://localhost:3000
```

## Next Steps

1. ✓ Setup complete
2. → Open http://localhost:3000/debug
3. → Explore debugging tools
4. → Read [DEBUGGING.md](DEBUGGING.md) for API details
5. → Run tests: `pytest backend/tests/ -v`

---
See [SETUP.md](SETUP.md) for detailed instructions or [README.md](README.md) for overview.
