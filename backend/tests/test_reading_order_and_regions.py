from pathlib import Path

from backend.core.grouping import form_regions
from backend.core.reading_graph import build_reading_graph
from backend.models import Block, BoundingBox, Document, Line, Page, Span
from backend.storage import ArtifactStore, StorageLayout


def _make_block(block_index: int, x0: float, y0: float, text: str, *, font_size: float = 11.0) -> Block:
    bbox = BoundingBox(x0=x0, y0=y0, x1=x0 + 120.0, y1=y0 + 24.0)
    span = Span(
        text=text,
        bbox=bbox,
        raw_bbox=bbox,
        sequence_index=0,
        font_name="Helvetica",
        font_size=font_size,
    )
    line = Line(line_index=0, text=text, bbox=bbox, raw_bbox=bbox, spans=[span])
    return Block(block_index=block_index, text=text, bbox=bbox, raw_bbox=bbox, lines=[line])


def _make_document() -> Document:
    page = Page(
        page_index=0,
        width=200.0,
        height=400.0,
        raw_bbox=BoundingBox(x0=0.0, y0=0.0, x1=200.0, y1=400.0),
        blocks=[
            _make_block(0, 20.0, 20.0, "Header"),
            _make_block(1, 20.0, 70.0, "Experience A"),
            _make_block(2, 20.0, 110.0, "Experience B"),
            _make_block(3, 120.0, 72.0, "Sidebar Note"),
        ],
    )
    return Document(source_path=Path("resume.pdf"), pages=[page])


def test_reading_order_is_geometric_and_deterministic(tmp_path: Path) -> None:
    store = ArtifactStore(StorageLayout(root=tmp_path / "artifacts"))
    document = _make_document()

    ordered = build_reading_graph(document, store=store)

    assert [node.block_id for node in ordered.reading_order_nodes] == [
        ordered.pages[0].blocks[0].block_id,
        ordered.pages[0].blocks[1].block_id,
        ordered.pages[0].blocks[3].block_id,
        ordered.pages[0].blocks[2].block_id,
    ]
    assert ordered.reading_order_nodes[0].child_node_ids
    assert ordered.metadata["reading_graph"]["node_count"] == 4
    assert (tmp_path / "artifacts" / "normalized" / f"{ordered.document_id}_stage3_ordered.json").exists()


def test_region_formation_keeps_isolated_blocks_visible(tmp_path: Path) -> None:
    store = ArtifactStore(StorageLayout(root=tmp_path / "artifacts"))
    document = build_reading_graph(_make_document(), store=store)

    grouped = form_regions(document, store=store)

    assert grouped.regions
    assert grouped.unknown_regions
    assert grouped.metadata["regions"]["region_count"] >= 1
    assert (tmp_path / "artifacts" / "normalized" / f"{grouped.document_id}_stage4_regions.json").exists()
