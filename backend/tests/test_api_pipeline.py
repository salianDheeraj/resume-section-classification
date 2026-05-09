from __future__ import annotations

import time
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.config import Settings


def _create_sample_pdf(path: Path) -> Path:
    document = fitz.open()
    page = document.new_page(width=200, height=300)
    page.insert_text((20, 36), "EXPERIENCE", fontsize=16, fontname="helv")
    page.insert_text((20, 64), "Acme Corp engineer", fontsize=11, fontname="helv")
    document.save(path)
    document.close()
    return path


def test_resume_pipeline_upload_status_and_result(tmp_path: Path) -> None:
    app = create_app(
        Settings(
            app_name="Test Engine",
            environment="test",
            api_prefix="/api",
            storage_root=tmp_path / "artifacts",
            background_job_limit=1,
        )
    )
    pdf_path = _create_sample_pdf(tmp_path / "resume.pdf")

    with TestClient(app) as client:
        with pdf_path.open("rb") as handle:
            upload_response = client.post(
                "/api/resume/upload",
                files={"file": ("resume.pdf", handle, "application/pdf")},
            )

        assert upload_response.status_code == 200
        upload_data = upload_response.json()
        job_id = upload_data["job_id"]
        assert upload_data["status"] in {"pending", "running"}

        status_data = None
        for _ in range(60):
            status_response = client.get(f"/api/resume/status/{job_id}")
            assert status_response.status_code == 200
            status_data = status_response.json()
            if status_data["status"] == "succeeded":
                break
            time.sleep(0.05)

        assert status_data is not None
        assert status_data["status"] == "succeeded"
        assert status_data["document_id"]

        result_response = client.get(f"/api/resume/result/{status_data['document_id']}")
        assert result_response.status_code == 200
        result_data = result_response.json()

        assert result_data["success"] is True
        assert result_data["document_id"] == status_data["document_id"]
        assert result_data["page_count"] == 1
        assert result_data["overlay_count"] >= 1
        assert result_data["artifacts"]["final_document"]
