# Agent instructions

A demo AI phone receptionist for a fictional ladies' beauty salon, built on a self-hosted Dograh
with bookings in Cal.com. Read `README.md` first: it has the setup, the architecture and the
known issues.

## Goal and constraints

- **Free stack:** free and, where possible, open-source services only. Don't switch to a paid
  provider (OpenAI, Deepgram, ElevenLabs, Vapi and similar) without asking the humans first.
- **Fixed Dograh version:** stay on Dograh 1.51.0, pinned in `dograh-setup/docker-compose.override.yaml`.
  The fixes in the README's "Known issues" were found on that version.
- **Localhost only:** never start Dograh's `tunnel` profile or its quick-start script, which
  publish the instance to the internet.

## Where things live

- **Agent instructions** are in `agent-prompt.md`; **prices and rules** in `services.md`.
  Edit these, then run `.venv/bin/python build_agent.py`; it updates the same agent and publishes it.
- **Tools** are defined in `TOOLS` in `build_agent.py`: Cal.com `check_slots`, `book_slot` and `end_call`.
- **Keys** are in `dograh/.cal_key` and `dograh/.dograh_key` (mode 600, git-ignored).
  Never print them, commit them or put them in a screenshot.
- **Dograh API:** http://127.0.0.1:8000/api/v1 with the `X-API-Key` header. UI: http://localhost:3010.

## How to test a change

1. **Text first:** `.venv/bin/python chat_test.py "caller line" "next line" ...`. It's fast and
   shows tool calls.
2. **Then voice:** a human makes a browser call through `site/index.html`, served on port 8090,
   or run `demo/recorder/record.sh` for a scripted call plus a video. Watch the video and read the
   transcript in Dograh; the scripted caller doesn't react to what the agent says.
3. **Clean up:** both make real Cal.com bookings, so cancel the test bookings afterwards.
4. **Check the prompt rules after any prompt change:**
   - It books only after a separate yes to the read-back of service, day, time and price.
   - It reads the phone number back digit by digit.
   - It never invents prices.
   - It never promises texts or reminders.

## Gotchas

- **Tool start messages:** keep `"messages": []` on the diary tools. A start message mutes the
  caller afterwards in 1.51.0. `end_call` is the exception: its message is the spoken goodbye.
- **Don't tell the model to say "one moment" before a tool call:** it says that phrase and then
  stops without giving the result.
- **Cal.com:**
  - Slot lookups need `cal-api-version: 2024-09-04`; bookings need `2024-08-13`.
  - Booking start times are in UTC.
  - Every booking needs an email on a domain that has a mail server.
- **Agent updates are drafts** until `/workflow/{id}/publish` runs. `build_agent.py` does that for you.
- **Free Gemini tier:** about 15 requests a minute and 500 a day. A 429 error means you hit the
  limit, not that something is broken.
