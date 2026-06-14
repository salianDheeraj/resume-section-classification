import urllib.request, json, sys

resp = urllib.request.urlopen("http://localhost:8000/api/labeling/resumes")
data = json.loads(resp.read())
print(f"Found {len(data)} PDFs")
for r in data[:8]:
    print(f"  [{r['directory']}] {r['category']}/{r['filename']}  ({r['labeled_count']} labels)")
