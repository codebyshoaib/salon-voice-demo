"""Create (or update) the salon receptionist agent and its tools in the local Dograh.

Run: .venv/bin/python build_agent.py
Reads keys from dograh/.dograh_key and dograh/.cal_key (git-ignored).
Re-running updates the same tools and agent by name instead of duplicating them.
"""

from pathlib import Path

import httpx

ROOT = Path(__file__).parent
DOGRAH = "http://127.0.0.1:8000/api/v1"
DOGRAH_KEY = (ROOT / "dograh/.dograh_key").read_text().strip()
CAL_KEY = (ROOT / "dograh/.cal_key").read_text().strip()
AGENT_NAME = "Salon receptionist (demo)"

dograh = httpx.Client(base_url=DOGRAH, headers={"X-API-Key": DOGRAH_KEY}, timeout=30)

# Cal.com needs an email that can receive mail; personal accounts cannot make it optional.
# Plus-address the account owner's inbox so confirmations reach the salon owner, not the caller.
owner = httpx.get("https://api.cal.com/v2/me", headers={"Authorization": f"Bearer {CAL_KEY}"}).json()["data"]["email"]
local, domain = owner.split("@")
BOOKING_EMAIL = f"{local}+salon-{{{{phone_digits}}}}@{domain}"

# Event types are found by slug, so the script works on any Cal.com account set up per the README.
event_types = httpx.get("https://api.cal.com/v2/event-types",
                        headers={"Authorization": f"Bearer {CAL_KEY}", "cal-api-version": "2024-06-14"}).json()["data"]
ids = {e["slug"]: e["id"] for e in event_types}
missing = {"salon-appointment", "patch-test"} - ids.keys()
if missing:
    raise SystemExit(f"Cal.com event types missing: {', '.join(sorted(missing))} (see README, step 3)")
APPOINTMENT_ID, PATCH_TEST_ID = ids["salon-appointment"], ids["patch-test"]

# shortcut: Cal.com key sits in the tool headers (stored in Dograh's DB); move to Dograh Credentials before real clients.
CAL_HEADERS = {"Authorization": f"Bearer {CAL_KEY}"}

TOOLS = [
    {
        "name": "check_slots",
        "description": "Check which appointment start times are free on one day. Call this before offering any time.",
        "category": "http_api",
        "definition": {
            "type": "http_api",
            "config": {
                "method": "GET",
                "url": "https://api.cal.com/v2/slots",
                "headers": {**CAL_HEADERS, "cal-api-version": "2024-09-04"},
                "preset_parameters": [
                    {"name": "timeZone", "type": "string", "value_template": "Europe/London", "required": True},
                ],
                "parameters": [
                    {"name": "eventTypeId", "type": "number", "required": True,
                     "description": f"{APPOINTMENT_ID} for any salon service, {PATCH_TEST_ID} for a patch test."},
                    {"name": "start", "type": "string", "required": True,
                     "description": "The day to check, as YYYY-MM-DD."},
                    {"name": "end", "type": "string", "required": True,
                     "description": "Same day as start, YYYY-MM-DD."},
                    {"name": "duration", "type": "number", "required": False,
                     "description": "Service length in minutes from the price list (30, 45, 60, 90, 120 or 180). Omit for a patch test."},
                ],
                "timeout_ms": 8000,
            },
            "messages": [],  # a start announcement left the caller muted after the tool ran (Dograh v1.51.0)
        },
    },
    {
        "name": "book_slot",
        "description": "Book an appointment or patch test. Only call after you have read back service, day, time and "
                       "price in a separate turn and the caller said yes to that read-back. Confirming the phone "
                       "number is not consent to book.",
        "category": "http_api",
        "definition": {
            "type": "http_api",
            "config": {
                "method": "POST",
                "url": "https://api.cal.com/v2/bookings",
                "headers": {**CAL_HEADERS, "cal-api-version": "2024-08-13"},
                "parameters": [
                    {"name": "start", "type": "string", "required": True,
                     "description": "The chosen start time copied exactly from a check_slots result, e.g. 2026-11-25T10:30:00.000+00:00."},
                    {"name": "eventTypeId", "type": "number", "required": True,
                     "description": f"{APPOINTMENT_ID} for a salon service, {PATCH_TEST_ID} for a patch test."},
                    {"name": "lengthInMinutes", "type": "number", "required": False,
                     "description": "Service length in minutes from the price list. Omit for a patch test."},
                    {"name": "name", "type": "string", "required": True, "description": "Caller's first name."},
                    {"name": "phone_e164", "type": "string", "required": True,
                     "description": "Caller's UK mobile in international format, e.g. +447911123456."},
                    {"name": "phone_digits", "type": "string", "required": True,
                     "description": "The same mobile as digits only, no plus, e.g. 447911123456."},
                    {"name": "service", "type": "string", "required": True, "description": "Service name from the price list."},
                ],
                "body_template": {
                    "start": "{{start}}",
                    "eventTypeId": "{{eventTypeId}}",
                    "lengthInMinutes": "{{lengthInMinutes}}",
                    "attendee": {
                        "name": "{{name}}",
                        "email": BOOKING_EMAIL,
                        "timeZone": "Europe/London",
                        "phoneNumber": "{{phone_e164}}",
                    },
                    "metadata": {"service": "{{service}}"},
                },
                "timeout_ms": 10000,
            },
            "messages": [],
        },
    },
    {
        "name": "end_call",
        "description": "End the call after saying goodbye.",
        "category": "end_call",
        # The model often calls end_call without words, so the tool speaks the goodbye itself.
        "definition": {"type": "end_call", "config": {}, "messages": [
            {"event": "start", "type": "text", "text": "Thanks for calling Rose Beauty Studio. Bye for now!"}]},
    },
]

prompt = (ROOT / "agent-prompt.md").read_text()
services = (ROOT / "services.md").read_text()
prompt = (
    prompt.split("# Agent instructions", 1)[-1]
    .replace("{paste services.md here}", services)
    .replace("{SALON_NAME}", "Rose Beauty Studio")
    .replace("{TOWN}", "Leeds")
    .replace("{{current_date}}", "{{current_time_Europe/London}} ({{current_weekday_Europe/London}})")
)


def upsert_tool(spec: dict) -> str:
    existing = {t["name"]: t for t in dograh.get("/tools/").json()}
    if spec["name"] in existing:
        uuid = existing[spec["name"]]["tool_uuid"]
        r = dograh.put(f"/tools/{uuid}", json=spec)
    else:
        r = dograh.post("/tools/", json=spec)
    r.raise_for_status()
    return r.json()["tool_uuid"]


def main() -> None:
    tool_uuids = [upsert_tool(t) for t in TOOLS]
    definition = {
        "nodes": [{
            "id": "1",
            "type": "startCall",
            "position": {"x": 0, "y": 0},
            "data": {
                "name": "Reception",
                "greeting_type": "text",
                "greeting": "Hello, Rose Beauty Studio, you're speaking to the salon's assistant. "
                            "This call may be recorded. How can I help?",
                "prompt": prompt,
                "allow_interrupt": True,
                "add_global_prompt": False,
                "delayed_start": False,
                "extraction_enabled": False,
                "tool_uuids": tool_uuids,
            },
        }],
        "edges": [],
        "viewport": {"x": 0, "y": 0, "zoom": 1},
    }
    agents = {w["name"]: w for w in dograh.get("/workflow/fetch").json()}
    if AGENT_NAME in agents:
        wid = agents[AGENT_NAME]["id"]
        r = dograh.put(f"/workflow/{wid}", json={
            "name": AGENT_NAME,
            "workflow_definition": definition,
            # Default 10 s idle (counted from greeting start) hung up on callers before they spoke.
            "workflow_configurations": {"max_user_idle_timeout": 20, "turn_start_strategy": "default"},
        })
    else:
        r = dograh.post("/workflow/create/definition", json={"name": AGENT_NAME, "workflow_definition": definition})
    r.raise_for_status()
    wid = r.json()["id"]
    p = dograh.post(f"/workflow/{wid}/publish")  # updates save as a draft; calls use the published version
    print(f"publish: {p.status_code} {p.text[:200] if p.status_code >= 400 else ''}")
    print(f"tools: {tool_uuids}\nagent {wid}: http://localhost:3010/workflow/{wid}")


if __name__ == "__main__":
    main()
