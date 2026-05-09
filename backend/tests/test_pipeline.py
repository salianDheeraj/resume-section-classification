from pathlib import Path

import asyncio

from backend.models import Document
from backend.services import ResumePipelineService


def test_pipeline_service_noop_without_stages() -> None:
    document = Document(source_path=Path("resume.pdf"))
    service = ResumePipelineService()

    async def run() -> None:
        result = await service.run(document)
        assert result.document.document_id == document.document_id
        assert result.traces == []

    asyncio.run(run())
