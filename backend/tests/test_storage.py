from pathlib import Path

from backend.storage import ArtifactStore, StorageLayout


def test_storage_layout_and_artifact_write(tmp_path: Path) -> None:
    layout = StorageLayout(root=tmp_path / "artifacts")
    layout.ensure()

    assert layout.raw_dir.exists()
    assert layout.normalized_dir.exists()
    assert layout.traces_dir.exists()
    assert layout.overlays_dir.exists()

    store = ArtifactStore(layout=layout)
    artifact = store.save_json("traces", "trace_1", {"status": "ok"})

    assert artifact.exists()
    assert artifact.read_text(encoding="utf-8") == '{\n  "status": "ok"\n}'
