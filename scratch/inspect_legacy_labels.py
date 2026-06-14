import json
from pathlib import Path

path = Path("/home/dheeraj/resume-artifact-store/labels/labels.jsonl")
if path.exists():
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    print(f"Total lines: {len(lines)}")
    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            # Search for role HEADING or section type SUMMARY or metadata
            role = data.get("role")
            section_type = data.get("section_type")
            metadata = data.get("metadata", {})
            if role == "HEADING" or section_type == "SUMMARY" or "section_box_id" in metadata:
                print(f"Line {i}: {line}")
        except Exception as e:
            print(f"Err on line {i}: {e}")
else:
    print("File not found")
