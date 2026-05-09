from __future__ import annotations

from pathlib import Path

import fitz

from backend.storage.artifacts import ArtifactStore


def render_page_image(page: fitz.Page, *, scale: float = 2.0, alpha: bool = False) -> bytes:
    matrix = fitz.Matrix(scale, scale)
    pixmap = page.get_pixmap(matrix=matrix, alpha=alpha)
    return pixmap.tobytes("png")


def save_page_image(store: ArtifactStore, *, document_id: str, page_index: int, image_bytes: bytes) -> Path:
    name = f"{document_id}_page_{page_index + 1:04d}"
    return store.save_png("overlays", name, image_bytes)
