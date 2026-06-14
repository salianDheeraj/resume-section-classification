import sys
from backend.labeling.store import LabelStore, LabelRecord

def test_store():
    store = LabelStore("backend/data/labels/test_labels.jsonl")
    
    # Clean up any existing test labels first
    store.delete("test_res", "block_1")

    # Save label
    rec1 = LabelRecord(resume_id="test_res", block_id="block_1", role="HEADING")
    store.save(rec1)
    print("Saved rec1")

    # Load labels
    all_recs = store.load_all()
    print("All records:", all_recs)
    assert len(all_recs) == 1
    assert all_recs[0].resume_id == "test_res"
    assert all_recs[0].block_id == "block_1"
    assert all_recs[0].role == "HEADING"

    # Save same block with different label (should overwrite)
    rec2 = LabelRecord(resume_id="test_res", block_id="block_1", role="SUB_HEADING")
    store.save(rec2)
    print("Saved rec2 (overwrite)")
    
    all_recs = store.load_all()
    print("All records after overwrite:", all_recs)
    assert len(all_recs) == 1
    assert all_recs[0].role == "SUB_HEADING"

    # Delete label
    deleted = store.delete("test_res", "block_1")
    assert deleted is True
    print("Deleted rec")
    
    all_recs = store.load_all()
    print("All records after delete:", all_recs)
    assert len(all_recs) == 0

    print("ALL TESTS PASSED!")

if __name__ == "__main__":
    test_store()
