from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.models import Block, Document


@dataclass(frozen=True, slots=True)
class BlockMetadata:
    document_id: str
    source_path: str
    block_id: str
    page_index: int
    block_index: int
    text: str
    text_length: int
    line_count: int
    bbox_x0: float
    bbox_y0: float
    bbox_x1: float
    bbox_y1: float
    bbox_width: float
    bbox_height: float


class BlockValidator:
    """Export every source block without classifying or filtering it."""

    @staticmethod
    def extract_metadata(
        block: Block,
        *,
        document_id: str,
        source_path: str,
        page_index: int,
        block_index: int,
    ) -> BlockMetadata:
        return BlockMetadata(
            document_id=document_id,
            source_path=source_path,
            block_id=block.block_id,
            page_index=page_index,
            block_index=block_index,
            text=block.text or "",
            text_length=len(block.text or ""),
            line_count=len(block.lines),
            bbox_x0=block.bbox.x0,
            bbox_y0=block.bbox.y0,
            bbox_x1=block.bbox.x1,
            bbox_y1=block.bbox.y1,
            bbox_width=block.bbox.width,
            bbox_height=block.bbox.height,
        )

    @classmethod
    def export_blocks(cls, document: Document, output_csv: Path | str) -> int:
        output_csv = Path(output_csv)
        output_csv.parent.mkdir(parents=True, exist_ok=True)

        rows = [
            cls.extract_metadata(
                block,
                document_id=document.document_id,
                source_path=str(document.source_path),
                page_index=page.page_index,
                block_index=block_index,
            )
            for page in document.pages
            for block_index, block in enumerate(page.blocks)
        ]

        fieldnames = list(BlockMetadata.__dataclass_fields__)
        with output_csv.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(asdict(row) for row in rows)

        return len(rows)
