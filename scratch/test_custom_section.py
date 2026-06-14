import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from backend.labeling.store import LabelStore, LabelRecord

def test():
    store_file = Path("scratch/test_labels_store.jsonl")
    if store_file.exists():
        store_file.unlink()

    store = LabelStore(str(store_file))
    
    # Simulate a bulk save of a section box with a custom heading name 'SUMMARY'
    records = [
        LabelRecord(
            resume_id="test_resume.pdf",
            block_id="block_1",
            section_type="SUMMARY",
            role="HEADING",
            parent_id=None,
            metadata={"section_box_id": "box_123", "box_x0": 10, "box_y0": 20, "box_x1": 100, "box_y1": 200}
        ),
        LabelRecord(
            resume_id="test_resume.pdf",
            block_id="block_2",
            section_type="SUMMARY",
            role=None,
            parent_id=None,
            metadata={"section_box_id": "box_123", "box_x0": 10, "box_y0": 20, "box_x1": 100, "box_y1": 200}
        )
    ]
    
    print("Saving bulk...")
    store.save_bulk(records)
    
    print("Loading by resume...")
    loaded = store.get_by_resume("test_resume.pdf")
    for block_id, rec in loaded.items():
        print(f"block_id: {block_id}")
        print(f"  section_type: {rec.section_type}")
        print(f"  role: {rec.role}")
        print(f"  metadata: {rec.metadata}")

    if store_file.exists():
        store_file.unlink()

if __name__ == "__main__":
    test()
