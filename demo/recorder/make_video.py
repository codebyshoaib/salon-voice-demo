"""Turn the simulated call (recording + turn log + Dograh transcript) into an MP4 with chat bubbles.

Usage: python3 make_video.py <rec dir> <out.mp4>
"""
import html, json, subprocess, sys, tempfile
from pathlib import Path

REC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
INTRO, OUTRO = 6.0, 6.0
GOODBYE = "Thanks for calling Rose Beauty Studio. Bye for now!"

log = json.loads((REC / "out_log.json").read_text())
run = json.loads((REC / "run.json").read_text())
caller_lines = [l.split("\t", 1)[1] for l in (REC / "caller-lines.tsv").read_text().splitlines()]

# Agent lines and the tool that runs after each caller line, from Dograh's transcript.
agent_lines, tool_after, booked_start, user_n = [], {}, None, 0
for m in run["logs"]["conversation"]:
    c = m.get("content") or ""
    if m["role"] == "user" and not c.startswith("The user has been quiet"):
        user_n += 1
    elif m["role"] == "assistant":
        if c.strip():
            agent_lines.append(c.strip())
        for t in m.get("tool_calls") or []:
            name = t["function"]["name"]
            tool_after[user_n] = name
            if name == "end_call":
                agent_lines.append(GOODBYE)
            if name == "book_slot":
                booked_start = json.loads(t["function"]["arguments"])["start"]

t0 = next(e["t"] for e in log if e["kind"] == "rec_start")
segs = [e for e in log if e["who"] in ("agent", "caller")]
agent_starts = [e for e in segs if e["who"] == "agent" and e["kind"] == "start"]
caller_starts = [e for e in segs if e["who"] == "caller" and e["kind"] == "start"]
assert len(agent_starts) == len(agent_lines), (len(agent_starts), agent_lines)
assert len(caller_starts) == len(caller_lines)

STATUS = {"check_slots": "Checking the diary in Cal.com…", "book_slot": "Booking the slot in Cal.com…",
          None: "AI model is deciding what to say…"}
events = []  # (time, kind, payload) in recording time
ai = ci = 0
for e in segs:
    t = e["t"] - t0
    if e["who"] == "agent" and e["kind"] == "start":
        events.append((t, "bubble", ("agent", agent_lines[ai]))); ai += 1
    elif e["who"] == "agent" and e["kind"] == "end":
        events.append((t, "status", "Listening…"))
    elif e["who"] == "caller" and e["kind"] == "start":
        events.append((t, "bubble", ("caller", caller_lines[ci]))); ci += 1
    elif e["who"] == "caller" and e["kind"] == "end":
        tool = tool_after.get(ci)
        events.append((t, "status", STATUS.get(tool if tool != "end_call" else None, STATUS[None])))
rec_len = next(e["t"] for e in log if e["kind"] == "rec_stop") - t0

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box} body{margin:0;width:1280px;height:720px;font-family:'DejaVu Sans',sans-serif;background:#fbf5f2;color:#3a2a2a;display:flex}
.side{width:420px;padding:44px 36px;background:#f3e1db;display:flex;flex-direction:column;gap:18px}
h1{font-family:Georgia,serif;font-size:34px;margin:0} .tag{font-style:italic;margin:0;color:#6a5050}
.status{margin-top:auto;padding:14px 16px;border-radius:12px;background:#fff;font-size:20px;font-weight:600;min-height:58px}
.stack{font-size:15px;line-height:1.55;color:#5a4545} .stack b{color:#3a2a2a}
.chat{flex:1;padding:36px 40px;display:flex;flex-direction:column;justify-content:flex-end;gap:14px;overflow:hidden}
.b{max-width:78%;padding:14px 18px;border-radius:18px;font-size:21px;line-height:1.4}
.b .w{display:block;font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;margin-bottom:4px;opacity:.75}
.agent{align-self:flex-start;background:#0f7a72;color:#fff;border-bottom-left-radius:4px}
.caller{align-self:flex-end;background:#fff;border:2px solid #c98b7b;border-bottom-right-radius:4px}
.old{opacity:.55} .card{margin:auto;text-align:center;max-width:900px} .card h1{font-size:46px;margin-bottom:18px}
.card p{font-size:23px;line-height:1.5;margin:10px 0} .card .s{font-size:18px;color:#6a5050}
</style></head><body>BODY</body></html>"""
SIDE = """<div class="side"><h1>Rose Beauty Studio</h1><p class="tag">AI phone receptionist · demo call</p>
<div class="stack"><b>Agent voice:</b> Piper (on the laptop)<br><b>Listening:</b> Dograh hosted<br><b>AI model:</b> Gemini Flash-Lite<br>
<b>Diary:</b> Cal.com (live)<br><b>Caller:</b> simulated, Piper voice</div><div class="status">STATUS</div></div>"""


def chat_page(bubbles, status):
    shown = bubbles[-6:]
    items = "".join(f'<div class="b {w}{" old" if i < len(shown) - 1 else ""}"><span class="w">{"Agent" if w == "agent" else "Caller"}</span>{html.escape(t)}</div>'
                    for i, (w, t) in enumerate(shown))
    return PAGE.replace("BODY", SIDE.replace("STATUS", html.escape(status)) + f'<div class="chat">{items}</div>')


def card(title, lines):
    ps = "".join(f'<p class="{c}">{html.escape(t)}</p>' for c, t in lines)
    return PAGE.replace("BODY", f'<div class="card"><h1>{html.escape(title)}</h1>{ps}</div>')


frames = [(card("Rose Beauty Studio: AI receptionist", [
    ("", "A full booking call, recorded live on 14 Dec 2026. The audio is unedited, including the pauses."),
    ("", "The caller is simulated with a second Piper voice. The agent, the diary check and the booking are real."),
    ("s", "Caller captions show the script; the agent heard it through speech to text.")]), INTRO)]
bubbles, status = [], "Calling…"
times = [0.0] + [t for t, _, _ in events] + [rec_len]
states = [(bubbles[:], status)]
for _, kind, payload in events:
    if kind == "bubble":
        bubbles.append(payload); status = "Agent speaking" if payload[0] == "agent" else "Caller speaking"
    else:
        status = payload
    states.append((bubbles[:], status))
for (b, s), a, z in zip(states, times, times[1:]):
    frames.append((chat_page(b, s), max(z - a, 0.04)))
when = booked_start[:16].replace("T", " at ") if booked_start else "?"
frames.append((card("Booked", [("", f"Cut and blow dry · {when} (UK time) · £48"),
                               ("", "The booking appeared in the salon's Cal.com diary, then was cancelled after the test."),
                               ("s", "Built with free tiers: Dograh 1.51.0 (open source), Piper, Gemini Flash-Lite, Cal.com.")]), OUTRO))

with tempfile.TemporaryDirectory() as d:
    d = Path(d); concat = []
    for i, (page, dur) in enumerate(frames):
        (d / f"{i}.html").write_text(page)
        subprocess.run(["google-chrome-stable", "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--window-size=1280,720", f"--screenshot={d}/{i}.png", f"file://{d}/{i}.html"],
                       check=True, capture_output=True)
        concat += [f"file '{d}/{i}.png'", f"duration {dur:.3f}"]
    concat.append(f"file '{d}/{len(frames) - 1}.png'")  # concat demuxer needs the last file repeated
    (d / "list.txt").write_text("\n".join(concat) + "\n")
    ms = int(INTRO * 1000)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                    "-i", str(REC / "out_call.webm"),
                    "-filter_complex", f"[1:a]adelay={ms}|{ms},apad[a]", "-map", "0:v", "-map", "[a]",
                    "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "28",
                    "-c:a", "aac", "-b:a", "96k", "-shortest", str(OUT)], check=True)
print(OUT, f"{len(frames)} frames")
