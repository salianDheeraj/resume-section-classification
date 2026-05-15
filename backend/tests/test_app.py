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
