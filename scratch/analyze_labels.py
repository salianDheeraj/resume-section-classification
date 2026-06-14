import json

path = "/home/dheeraj/resume-artifact-store/labels/labels.jsonl"
data = open(path).readlines()
lines = [json.loads(l) for l in data if l.strip() and "__schema" not in l]
print(f"Total records: {len(lines)}")
roles = [l for l in lines if l.get("role")]
print(f"Records with role: {len(roles)}")
secs = [l for l in lines if l.get("section_type")]
print(f"Records with section_type: {len(secs)}")
by_resume = {}
for l in lines:
    rid = l["resume_id"]
    by_resume.setdefault(rid, []).append(l)
print(f"\nResumes with labels: {len(by_resume)}")
for rid, recs in list(by_resume.items())[:5]:
    has_role = [r for r in recs if r.get("role")]
    has_section = [r for r in recs if r.get("section_type")]
    print(f"\n  resume_id: {rid}")
    print(f"    total records: {len(recs)}, with role: {len(has_role)}, with section: {len(has_section)}")
    for r in recs[:3]:
        print(f"    {json.dumps(r)}")

print("\nAll records with role:")
for r in roles:
    print(json.dumps(r))
