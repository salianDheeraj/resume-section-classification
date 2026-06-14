from backend.labeling.store import LabelStore
store = LabelStore("/home/dheeraj/resume-artifact-store/labels/labels.jsonl")
all_labels = store.load_all()
print(f"Total loaded: {len(all_labels)}")
counted = 0
for r in all_labels:
    cond = not (r.section_type is None and r.role is None and r.parent_id is None)
    if cond:
        counted += 1
        print(f"Counted: {r.resume_id} | {r.block_id} | sec={r.section_type} | role={r.role} | parent={r.parent_id}")
print(f"Total counted: {counted}")
