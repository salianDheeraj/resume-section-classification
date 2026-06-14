from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from backend.core.extraction.artifacts import ExtractionArtifactBundle
from backend.core.extraction.pdf import ExtractionResult, extract_pdf_document
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class PdfExtractionPipeline:
    store: ArtifactStore | None = None
    render_page_images_enabled: bool = False
    image_scale: float = 2.0

    def extract(self, source_path: Path) -> ExtractionResult:
        return extract_pdf_document(
            source_path,
            store=self.store,
            render_page_images_enabled=self.render_page_images_enabled,
            image_scale=self.image_scale,
        )

    async def run(self, source_path: Path) -> ExtractionResult:
        return await asyncio.to_thread(self.extract, source_path)
