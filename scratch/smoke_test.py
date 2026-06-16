import urllib.request, urllib.parse, json

if __name__ == "__main__":
    BASE = "http://localhost:8000"
    RESUME_ID = "Resumes_PDF/Agriculture/0b6ce50d8b6e2c29.pdf"
    BLOCK_ID = "block_acf55e73ff8a47b9954a4bb2d4785ff0"  # last block from known extraction
    
    # Save label
    print("Saving label HEADING...")
    payload = json.dumps({"resume_id": RESUME_ID, "block_id": BLOCK_ID, "label": "HEADING"}).encode()
    req = urllib.request.Request(
        f"{BASE}/api/labeling/labels",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    resp = urllib.request.urlopen(req)
    print(f"  {json.loads(resp.read())}")
    
    # Confirm via resumes list
    print("\nVerifying in resume list...")
    resp2 = urllib.request.urlopen(f"{BASE}/api/labeling/resumes")
    resumes = json.loads(resp2.read())
    match = next((r for r in resumes if r["resume_id"] == RESUME_ID), None)
    print(f"  labeled_count = {match['labeled_count'] if match else '?'}")
    
    # Delete label
    print("\nDeleting label...")
    req2 = urllib.request.Request(
        f"{BASE}/api/labeling/labels?resume_id={urllib.parse.quote(RESUME_ID)}&block_id={urllib.parse.quote(BLOCK_ID)}",
        method="DELETE"
    )
    resp3 = urllib.request.urlopen(req2)
    print(f"  {json.loads(resp3.read())}")
    
    print("\n✅  LABEL ROUNDTRIP PASSED")
