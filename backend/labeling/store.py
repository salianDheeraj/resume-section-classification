from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LabelRecord(BaseModel):
    resume_id: str
    block_id: str

    # Section the block belongs to.
    # Allowed values (Phase 1): EDUCATION, EXPERIENCE, SKILLS, PERSONAL_DETAILS,
    # MISCELLANEOUS, or None.
    section_type: Optional[str] = None

    # Role of the block within its section.
    # Allowed values (Phase 1): HEADING, or None.
    # Future: SUB_HEADING, CONTENT.
    role: Optional[str] = None

    # Optional link to parent block_id (for future hierarchical annotations).
    parent_id: Optional[str] = None

    # Extensible key-value metadata for future phases.
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Backward compatibility helper
# ---------------------------------------------------------------------------

def _migrate_legacy_record(data: dict) -> dict:
    """Convert old flat-label records to the new extensible schema.

    Old format:  {"resume_id": ..., "block_id": ..., "label": "HEADING"}
    New format:  {"resume_id": ..., "block_id": ..., "role": "HEADING", ...}
    """
    if "label" in data and "role" not in data:
        old_label = data.pop("label", None)
        if old_label == "HEADING":
            data["role"] = "HEADING"
        # NOT_HEADING → role stays None (unassigned)
        data.setdefault("section_type", None)
        data.setdefault("parent_id", None)
        data.setdefault("metadata", {})
    return data


# ---------------------------------------------------------------------------
# Label Store
# ---------------------------------------------------------------------------

SCHEMA_VERSION = 1
SCHEMA_HEADER_KEY = "__schema_version__"


class LabelStore:
    def __init__(self, file_path: str = "data/labels/labels.jsonl"):
        self.file_path = Path(file_path)
        self.lock = Lock()
        self._ensure_directory()

    def _ensure_directory(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def load_all(self) -> List[LabelRecord]:
        """Load all labeled records from the JSONL file with backward compat migration."""
        if not self.file_path.exists():
            return []

        records: List[LabelRecord] = []
        with self.lock:
            with open(self.file_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        # Skip schema version header line
                        if SCHEMA_HEADER_KEY in data:
                            continue
                        data = _migrate_legacy_record(data)
                        records.append(LabelRecord(**data))
                    except Exception:
                        pass
        return records

    def _write_all(self, records: List[LabelRecord]) -> None:
        """Overwrite the JSONL file with a schema header + all records."""
        with open(self.file_path, "w", encoding="utf-8") as f:
            # Schema version header (first line)
            f.write(json.dumps({SCHEMA_HEADER_KEY: SCHEMA_VERSION}) + "\n")
            for r in records:
                f.write(json.dumps(r.model_dump()) + "\n")

    def save(self, record: LabelRecord) -> None:
        """Save or update a single label record."""
        records = self.load_all()
        filtered = [
            r for r in records
            if not (r.resume_id == record.resume_id and r.block_id == record.block_id)
        ]
        if not (record.section_type is None and record.role is None and record.parent_id is None):
            filtered.append(record)
        with self.lock:
            self._write_all(filtered)

    def save_bulk(self, updates: List[LabelRecord]) -> None:
        """Upsert multiple records atomically. Used by the section-box bulk API."""
        if not updates:
            return
        resume_id = updates[0].resume_id
        update_map: Dict[str, LabelRecord] = {r.block_id: r for r in updates}

        records = self.load_all()
        filtered = [
            r for r in records
            if not (r.resume_id == resume_id and r.block_id in update_map)
        ]
        non_empty = [
            r for r in update_map.values()
            if not (r.section_type is None and r.role is None and r.parent_id is None)
        ]
        filtered.extend(non_empty)
        with self.lock:
            self._write_all(filtered)

    def delete(self, resume_id: str, block_id: str) -> bool:
        """Delete a label record. Returns True if a record was deleted."""
        records = self.load_all()
        original_len = len(records)
        filtered = [
            r for r in records
            if not (r.resume_id == resume_id and r.block_id == block_id)
        ]
        if len(filtered) == original_len:
            return False
        with self.lock:
            self._write_all(filtered)
        return True

    def get_by_resume(self, resume_id: str) -> Dict[str, LabelRecord]:
        """Get block_id → LabelRecord mapping for a specific resume."""
        records = self.load_all()
        return {r.block_id: r for r in records if r.resume_id == resume_id}

    def delete_by_resume(self, resume_id: str) -> int:
        """Delete ALL label records for a resume. Returns the count of deleted records."""
        records = self.load_all()
        kept = [r for r in records if r.resume_id != resume_id]
        deleted_count = len(records) - len(kept)
        with self.lock:
            self._write_all(kept)
        return deleted_count
