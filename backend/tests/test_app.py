from fastapi.testclient import TestClient

from backend.api import create_app
from backend.core.config import Settings


def test_health_endpoint_uses_runtime_settings(tmp_path) -> None:
    app = create_app(
        Settings(
            app_name="Test Engine",
            environment="test",
            api_prefix="/api",
            storage_root=str(tmp_path / "artifacts-test"),
        )
    )

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["app_name"] == "Test Engine"


def test_resume_upload_requires_file(tmp_path) -> None:
    app = create_app(
        Settings(
            app_name="Test Engine",
            environment="test",
            api_prefix="/api",
            storage_root=str(tmp_path / "artifacts-test"),
        )
    )

    with TestClient(app) as client:
        response = client.post("/api/resume/upload")

    assert response.status_code == 422


def test_entries_endpoint_returns_assembled_entries(tmp_path) -> None:
    settings = Settings(
        app_name="Test Engine",
        environment="test",
        api_prefix="/api",
        storage_root=str(tmp_path / "artifacts-test"),
    )
    
    from backend.storage.layout import StorageLayout
    from backend.models import BoundingBox, Block, Line, Span, Document, Page
    from pathlib import Path
    
    layout = StorageLayout(root=settings.storage_root)
    layout.normalized_dir.mkdir(parents=True, exist_ok=True)
    
    span = Span(text="Software engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), font_size=12)
    line = Line(line_index=0, text="Software engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), spans=[span])
    block = Block(block_index=0, text="Software engineer", bbox=BoundingBox(x0=50, y0=50, x1=150, y1=70), lines=[line])
    
    doc = Document(
        document_id="test_doc_123",
        source_path=Path("/test/resume.pdf"),
        parser_version="0.1.0",
        pages=[
            Page(
                page_index=0,
                width=612.0,
                height=792.0,
                blocks=[block],
            )
        ],
    )
    
    doc_path = layout.normalized_dir / "stage2_test_doc_123.json"
    doc_path.write_text(doc.model_dump_json(), encoding="utf-8")
    
    app = create_app(settings)
    from backend.core.config import get_settings
    app.dependency_overrides[get_settings] = lambda: settings
    
    with TestClient(app) as client:
        response = client.get("/api/debug/entries/test_doc_123")
        
    assert response.status_code == 200
    res_json = response.json()
    assert res_json["document_id"] == "test_doc_123"
    assert res_json["role_candidates_count"] == 1
    assert res_json["entries_count"] == 1
    assert res_json["entries"][0]["role_titles"] == ["Software engineer"]
