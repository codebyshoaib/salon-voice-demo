# Salon voice receptionist (demo)

An AI phone receptionist for a fictional ladies-only beauty salon, Rose Beauty Studio in Leeds.
You talk to it in the browser. It checks a real Cal.com diary, offers two times, reads the
booking back and books it after you say yes. Everything runs on free tiers.

Demo only: the prices are illustrative, there's one test calendar and no client data.

**Watch it first:** [`demo/salon-demo-call.mp4`](demo/salon-demo-call.mp4) is a 2-minute booking call
recorded on 14 Dec 2026, with no edits. The caller is simulated with a second Piper voice; the
agent, the diary check and the booking are real. Download the file if GitHub doesn't play it.

## How it works

```
your voice -> Dograh -> listening (Dograh hosted) -> AI model (Gemini) <-> diary (Cal.com)
                                                          |
your speaker <- Dograh <- voice (Piper, via Speaches) <---+
```

| Part | Used for | Runs | Open source |
|---|---|---|---|
| [Dograh](https://github.com/dograh-hq/dograh) 1.51.0 | Runs the call and the agent; web widget; transcripts | Your laptop (Docker) | Yes |
| Piper voice via [Speaches](https://github.com/speaches-ai/speaches) | Speaking (British female voice) | Your laptop (Docker) | Yes |
| Dograh hosted listening | Speech to text | Internet (free) | No |
| Google Gemini 3.5 Flash-Lite | Deciding what to say and when to use the diary | Internet (free tier, 500 requests a day, about 25 calls) | No |
| Cal.com | The salon diary | Internet (free account) | Yes |

The agent is defined in this repo: `agent-prompt.md` holds its instructions, `services.md` holds
prices and rules, and `build_agent.py` loads both into Dograh along with three tools (check the
diary, book a slot, end the call).

## What you need

- Docker with Compose 2.24 or newer, and about 8 GB of free RAM (6 containers plus Speaches).
- Python 3.10 or newer.
- Chrome or another browser with a microphone.
- Two free accounts in your own name: [Cal.com](https://cal.com) and
  [Google AI Studio](https://aistudio.google.com) (for a Gemini API key).
- An email inbox that accepts plus-addresses (Gmail does). See step 3.

Setup takes about an hour the first time.

## Setup

### 1. Start Dograh

```bash
git clone <this repo> salon-voice-demo && cd salon-voice-demo
git clone https://github.com/dograh-hq/dograh dograh      # git-ignored here
cp dograh-setup/docker-compose.override.yaml dograh/
cp dograh-setup/env.example dograh/.env && chmod 600 dograh/.env
# fill every empty value in dograh/.env with: openssl rand -hex 32
cd dograh && docker compose up -d && cd ..
```

The override pins Dograh to 1.51.0, binds every port to localhost only, turns off Dograh's
analytics and adds the Speaches service. Don't use Dograh's quick-start script: it also opens a
public Cloudflare tunnel with sign-up switched on.

Open http://localhost:3010 and create your account. Then set `ENABLE_SIGNUP=false` in
`dograh/.env` and run `docker compose up -d api` in `dograh/`.

Ports used: 3010 (UI), 8000 (API), 8100 (Speaches), 5433 (Postgres), 6379 (Redis). If one is
already taken on your machine, change it in `dograh/docker-compose.override.yaml`.

### 2. Download the voice

```bash
curl -X POST http://127.0.0.1:8100/v1/models/speaches-ai/piper-en_GB-jenny_dioco-medium
```

The download command follows the Speaches docs; it hasn't been re-run on a fresh machine.
To hear the voice: `curl -s -o test.wav http://127.0.0.1:8100/v1/audio/speech -H 'content-type: application/json' -d '{"model":"speaches-ai/piper-en_GB-jenny_dioco-medium","voice":"en_GB-jenny_dioco-medium","input":"Hello, Rose Beauty Studio."}'`

### 3. Set up Cal.com (the diary)

In your Cal.com account:

1. **Availability:** create a schedule called "Salon hours" in Europe/London: Tuesday to
   Saturday 09:00–18:00, Thursday until 20:00. Make it the default.
2. **Event type "Appointment":** its URL slug must be **`salon-appointment`**. Turn on multiple
   durations: 30, 45, 60, 90, 120 and 180 minutes (default 60).
3. **Event type "Patch test":** slug **`patch-test`**, 5 minutes.
4. **On both event types:** add a required phone question ("Mobile", the attendee phone number field).
5. **API key:** Settings, Developer, API keys. Save it to `dograh/.cal_key`, then run
   `chmod 600 dograh/.cal_key`.

The build script finds the two event types by their slugs, so the slugs must match exactly.

Cal.com needs an email address for every booking. The agent books as
`<you>+salon-<phone digits>@<your domain>`, so booking emails land in your own inbox.
Cal.com rejects domains with no mail server and Ofcom drama numbers (07700 900xxx). Test with a
real-format mobile number such as 07911 123456.

### 4. Connect the AI model, the voice and listening in Dograh

These steps are done in the Dograh UI. The menu names below may differ slightly from what you see.

1. **Model connections:**
   - **Google:** add a connection with your Gemini API key from Google AI Studio.
   - **Speaches:** add a connection with base URL `http://speaches:8000/v1` and no key.
   - **Dograh:** a connection already exists after install, and it does the listening.
2. **Model configuration:** create one called "Salon free stack" and make it the organisation default:
   - **AI model:** Google, model `gemini-3.5-flash-lite`.
   - **Listening (STT):** the Dograh connection, default settings.
   - **Voice (TTS):** Speaches, model `speaches-ai/piper-en_GB-jenny_dioco-medium`, voice
     `en_GB-jenny_dioco-medium`, speed 1.
3. **API key:** create a Dograh API key. Save it to `dograh/.dograh_key`, then run
   `chmod 600 dograh/.dograh_key`.

### 5. Build the agent

```bash
python3 -m venv .venv && .venv/bin/pip install httpx
.venv/bin/python build_agent.py
```

The script creates the tools and the "Salon receptionist (demo)" agent and publishes it.
Re-running it updates the same agent; run it again whenever you change the prompt or the price list.

### 6. Make a browser call

1. In Dograh, open the agent and create a web widget embed token. Allow the domains
   `localhost` and `127.0.0.1`.
2. Paste the token over `PASTE_YOUR_EMBED_TOKEN` in `site/index.html`.
3. Serve the page and open it:

   ```bash
   python3 -m http.server 8090 --bind 127.0.0.1 --directory site
   ```

   Then go to http://localhost:8090.
4. Click **Talk to Agent**, allow the microphone and say something like "I'd like a cut and blow
   dry on Wednesday afternoon."

Each call's transcript is in Dograh under the agent's runs.

## Testing

**Text chat (no audio, quick):**

```bash
.venv/bin/python chat_test.py "Hi, can I book a cut and blow dry?" "Wednesday afternoon" "3pm please"
```

It prints the agent's replies, its tool calls and how long each turn took. It makes **real
bookings** in Cal.com, so cancel them afterwards.

**Voice without talking (optional):** `fake_mic_call.sh recording.wav 50` opens a separate Chrome
that uses a WAV file as its microphone. It needs the `chrome-cdp` helper from Shoaib's setup, so
skip it unless you have that.

**Record a demo video:** `demo/recorder/record.sh` plays the caller lines in
`demo/recorder/caller-lines.tsv` through a Chrome window. It waits for the agent to finish each
reply, records both voices, renders `demo/salon-demo-call.mp4` and cancels the test booking.
It needs ffmpeg and Chrome, and leaves the window alone for about 2 minutes.

**Cases to try by voice.** Only the first has passed by voice so far.

- [ ] Cut and blow dry, tomorrow afternoon
- [ ] Root colour for a new client: patch test booked first, at least 48 hours before
- [ ] Requested day fully booked: offers the nearest other day
- [ ] Caller changes service halfway
- [ ] Mobile number misheard: the read-back catches it
- [ ] "Do you do men's cuts?": polite no
- [ ] "I'm pregnant, is the facial safe?": hand-off, no advice
- [ ] Price not on the list: no guess
- [ ] "Are you a real person?": says it's the salon's AI assistant
- [ ] Background noise, a strong accent, talking over the agent
- [ ] Booking shows in Cal.com at the right UK time

## Known issues

- **About 3 seconds of silence** after the caller stops: about 1.5 s for the AI model, 0.8 s for
  Cal.com and 0.6 s for the voice.
- **Listening goes to Dograh's hosted service:**
  - Dograh's local listening option (Speaches/Whisper) never receives the caller's audio in this
    version ([dograh#800](https://github.com/dograh-hq/dograh/issues/800)).
  - So call audio leaves your laptop.
- **No "let me check" message on the diary tools:** in 1.51.0 a tool start message left the
  caller muted afterwards. Asking the model to say "One moment" itself made it stop after that
  phrase without offering times, so it now goes straight to the times.
- **The goodbye is a fixed line on the end-call tool:** the model kept hanging up without words.
- **Dograh asks "are you still there?"** if the caller says nothing within 3 seconds of the
  greeting. That's built into Dograh, separate from the 20-second silence limit.
- **Speech to text mishears synthetic voices:** "cut and blow dry" came through as "carton blow
  dry". The agent still picked the right service.
- **Silence timeout is 20 seconds:** the default 10 s counted from the start of the greeting and
  hung up before the caller spoke.
- **Gemini free tier is about 25 calls a day:**
  - Groq's free tier stalled after about 3 turns.
  - Gemma 4 was too slow and couldn't use the tools.
  - A model run on a laptop CPU took about 26 s per reply.

## Not built yet

- Phone numbers (Twilio)
- A hand-off to a real person: the instructions mention it, but no transfer tool is connected yet
- Choosing a stylist
- Moving or cancelling bookings
- SMS reminders and deposits
- Links to salon systems (Fresha, Phorest, Booksy)

## Files

| File | What it is |
|---|---|
| `agent-prompt.md` | The agent's instructions |
| `services.md` | Services, prices, opening hours and rules |
| `build_agent.py` | Loads the prompt and tools into Dograh and publishes the agent |
| `chat_test.py` | Text-chat tester |
| `fake_mic_call.sh` | Automated voice call with a WAV file as the microphone |
| `site/index.html` | The fictional salon's page with the call widget |
| `dograh-setup/` | The Dograh override (version pin, localhost ports, Speaches) and the `.env` template |
| `demo/` | The demo video and the script that records it |
| `voice-samples/` | The voices we compared; Piper "jenny" is the one in use |

Keys live in `dograh/.cal_key` and `dograh/.dograh_key`. The whole `dograh/` folder is git-ignored.
