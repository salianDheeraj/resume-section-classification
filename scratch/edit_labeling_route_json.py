from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/backend/api/routes/labeling.py")
content = file_path.read_text(encoding="utf-8")

old_imports = """import hashlib
from backend.models import Document"""

new_imports = """import hashlib
import json
from backend.models import Document"""

if old_imports in content and "import json" not in content:
    content = content.replace(old_imports, new_imports)
    file_path.write_text(content, encoding="utf-8")
    print("Successfully imported json in labeling.py")
else:
    print("json already imported or imports block not found")
