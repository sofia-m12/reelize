import os
import sys
import time

import httpx

import db

WAIT_SECONDS = 900

if len(sys.argv) != 2:
    sys.exit("usage: check_save.py <link>")

response = httpx.post(
    "http://localhost:8000/save",
    headers={"X-Token": os.environ["SAVE_TOKEN"]},
    json={"url": sys.argv[1]},
    timeout=10,
)
if response.status_code != 200:
    sys.exit(f"not saved: {response.status_code} {response.text}")

save_id = response.json()["id"]
deadline = time.monotonic() + WAIT_SECONDS
seen = None
while time.monotonic() < deadline:
    save = db.get_save(save_id)
    now = (save["status"], save["error"])
    if now != seen:
        print(f"save {save_id}: {now[0]}" + (f" ({now[1]})" if now[1] else ""), flush=True)
        seen = now
    if save["status"] == "ready":
        print("summary:", save["summary"])
        print("tags:", save["tags"])
        print("collection:", db.get_collection(save_id) or "Unsorted")
        for item in db.get_items(save_id):
            print("item:", item["kind"], item["name"], item["url"] or "", item["stars"] or "")
        sys.exit(0)
    if save["status"] == "failed":
        sys.exit(1)
    if save["error"]:
        sys.exit(2)
    time.sleep(1)
print("gave up waiting")
sys.exit(2)
