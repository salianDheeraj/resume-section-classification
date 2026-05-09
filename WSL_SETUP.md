# WSL Setup Guide

Complete guide for setting up and running the project in Windows Subsystem for Linux (WSL2).

## Quick Setup for WSL2

```bash
# 1. Install Python 3.12
sudo apt update && sudo apt install -y python3.12 python3.12-venv python3-pip

# 2. Install Node.js (WSL native - IMPORTANT!)
sudo apt install -y nodejs npm

# 3. Verify correct binaries (not Windows versions)
which python3   # Should be /usr/bin/python3
which npm       # Should be /usr/bin/npm
which node      # Should be /usr/bin/node

# 4. Navigate to project
cd /home/dheeraj/resume-section-classification-v2

# 5. Setup backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 6. Setup frontend
npm install

# 7. Run tests to verify
pytest backend/tests/ -v
```

## Common WSL Issues & Fixes

### Issue 1: npm command uses Windows version

**Symptom**: Error like "CMD.EXE was started with path... UNC paths are not supported"

**Root Cause**: Windows npm is being used instead of WSL native npm

**Diagnosis**:
```bash
which npm
# WRONG: /mnt/c/Program Files/nodejs/npm
# CORRECT: /usr/bin/npm
```

**Fix**:
```bash
# Install WSL native Node.js
sudo apt update
sudo apt install -y nodejs npm

# Clean modules
rm -rf node_modules package-lock.json

# Reinstall with correct npm
npm install
```

**Verify**:
```bash
which npm      # Should show /usr/bin/npm
npm --version  # Should show v20+ or v18+
```

### Issue 2: Python command not found

**Symptom**: `command not found: python`

**Root Cause**: Python not installed or not in PATH

**Fix**:
```bash
# Install Python 3.12
sudo apt install -y python3.12 python3.12-venv python3-pip

# Create alias (optional)
echo "alias python='python3'" >> ~/.zshrc
source ~/.zshrc

# Verify
python3 --version
python --version  # if alias created
```

### Issue 3: Virtual environment issues

**Symptom**: Packages not found or commands failing

**Fix**:
```bash
# Remove existing venv
rm -rf .venv

# Create fresh venv with Python 3.12
python3.12 -m venv .venv

# Activate
source .venv/bin/activate

# Verify (prompt should show (.venv))
echo $VIRTUAL_ENV

# Reinstall packages
pip install -e ".[dev]"
```

### Issue 4: Permission denied on node_modules

**Symptom**: `permission denied: ./node_modules/.bin/tsc`

**Root Cause**: node_modules created with wrong permissions (usually from Windows npm)

**Fix**:
```bash
# Remove node_modules
rm -rf node_modules package-lock.json

# Fix npm permissions
npm cache clean --force

# Reinstall
npm install
```

### Issue 5: Git line endings causing issues

**Symptom**: Scripts failing with `\r` (carriage return) errors

**Fix**:
```bash
# Configure git for WSL (one-time)
git config --global core.autocrlf input

# If already cloned, fix line endings
git rm --cached -r .
git reset --hard HEAD

# Verify
file .git/config  # Should show "ASCII text"
```

## Environment Setup (.zshrc / .bashrc)

Add this to `~/.zshrc` or `~/.bashrc`:

```bash
# Project specific
alias proj="cd /home/dheeraj/resume-section-classification-v2"
alias venv="source .venv/bin/activate"
alias dev="npm run dev"
alias test="pytest backend/tests/ -v"
alias backend="uvicorn backend.api.app:app --reload"

# WSL specific
export PATH="/usr/local/bin:/usr/bin:/bin:$PATH"

# Ensure native tools
export NODE_PATH="/usr/bin/node"
export NPM_PATH="/usr/bin/npm"
```

Then reload:
```bash
source ~/.zshrc
```

## Terminal 1: Backend

```bash
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
uvicorn backend.api.app:app --reload
```

## Terminal 2: Frontend

```bash
cd /home/dheeraj/resume-section-classification-v2
npm run dev
```

## Terminal 3: Tests

```bash
cd /home/dheeraj/resume-section-classification-v2
source .venv/bin/activate
pytest backend/tests/ -v
```

## Accessing Application

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Dashboard | http://localhost:3000/debug |

## Advanced: Using nvm for Node.js

For more control over Node.js version:

```bash
# Install nvm
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash

# Reload shell
source ~/.zshrc

# Install Node.js LTS
nvm install --lts

# Use it
nvm use --lts

# Verify
node --version
npm --version
```

## Debugging

### Check installed tools
```bash
which python python3 python3.12
which node npm
which git
```

### Check PATH
```bash
echo $PATH
# Should start with /usr/... not /mnt/c/...
```

### Verify project structure
```bash
cd /home/dheeraj/resume-section-classification-v2
ls -la
# Should show: backend/ app/ package.json pyproject.toml etc.
```

### Test backend
```bash
source .venv/bin/activate
python -c "import backend; print('✓ Backend imports OK')"
```

### Test frontend
```bash
npm list react next
```

## Performance Tips

1. **Use WSL2** (not WSL1) for better performance
2. **Store project in WSL filesystem** (not `/mnt/c/...`)
3. **Use native tools** (WSL npm, not Windows npm)
4. **Enable caching**:
   ```bash
   npm config set cache ~/.npm
   ```

## VS Code Integration

### Recommended Extensions

- Remote - WSL (ms-vscode-remote.remote-wsl)
- Python (ms-python.python)
- TypeScript Vue Plugin (Vue) (Vue.volar)

### Open project in WSL

```bash
# From Windows PowerShell
wsl code /home/dheeraj/resume-section-classification-v2
```

### Or from WSL terminal
```bash
code .
```

## Troubleshooting Checklist

- [ ] Python 3.12 installed: `python3 --version`
- [ ] npm from WSL: `which npm` → `/usr/bin/npm`
- [ ] node from WSL: `which node` → `/usr/bin/node`
- [ ] venv activated: `which python` → path includes `.venv`
- [ ] Backend tests pass: `pytest backend/tests/ -v`
- [ ] npm packages installed: `ls node_modules | head`
- [ ] Backend server starts: `uvicorn backend.api.app:app --reload`
- [ ] Frontend server starts: `npm run dev`

## Still Having Issues?

1. **Clean everything**:
   ```bash
   rm -rf .venv node_modules package-lock.json .next
   ```

2. **Reinstall fresh**:
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   npm install
   ```

3. **Verify tools**:
   ```bash
   python3 --version
   npm --version
   node --version
   ```

4. **Check SETUP.md** and **README.md** for detailed docs

## Resources

- [WSL2 Official Docs](https://docs.microsoft.com/en-us/windows/wsl/)
- [Node.js in WSL2](https://learn.microsoft.com/en-us/windows/dev-environment/javascript/nodejs-on-wsl)
- [Python in WSL2](https://learn.microsoft.com/en-us/windows/python/web-frameworks)
- [VS Code WSL Extension](https://code.visualstudio.com/docs/remote/wsl)

---

**Status**: ✓ Complete  
**Last Updated**: 2026-05-07  
**For**: WSL2 on Windows
