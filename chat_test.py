"""Text-chat the salon agent through Dograh (no audio), printing replies and tool calls.

Run: .venv/bin/python chat_test.py "first caller line" "second caller line" ...
"""

import json
import sys
import time
from pathlib import Path

import httpx

KEY = (Path(__file__).parent / "dograh/.dograh_key").read_text().strip()
c = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", headers={"X-API-Key": KEY}, timeout=90)
WORKFLOW_ID = next(w["id"] for w in c.get("/workflow/fetch").json() if w["name"] == "Salon receptionist (demo)")


def turns(rid: int) -> list[dict]:
    return c.get(f"/workflow/{WORKFLOW_ID}/text-chat/sessions/{rid}").json()["session_data"]["turns"]


def wait_done(rid: int, n: int) -> list[dict]:
    for _ in range(120):
        t = turns(rid)
        if len(t) >= n and all(x["status"] == "completed" for x in t):
            return t
        time.sleep(0.5)
    raise TimeoutError("agent did not finish its turn")


def show(turn: dict) -> None:
    for e in turn.get("events", []):
        if "tool" in e["type"]:
            print(f"   [{e['type']}] {json.dumps(e.get('payload'))[:400]}")
    if turn.get("assistant_message"):
        print(f"AGENT: {turn['assistant_message']['text']}")


rid = c.post(f"/workflow/{WORKFLOW_ID}/text-chat/sessions", json={"name": "chat_test"}).json()["workflow_run_id"]
show(wait_done(rid, 1)[-1])
for i, msg in enumerate(sys.argv[1:], start=2):
    print(f"\nCALLER: {msg}")
    t0 = time.time()
    c.post(f"/workflow/{WORKFLOW_ID}/text-chat/sessions/{rid}/messages", json={"text": msg}).raise_for_status()
    show(wait_done(rid, i)[-1])
    print(f"   ({time.time() - t0:.1f}s)")
