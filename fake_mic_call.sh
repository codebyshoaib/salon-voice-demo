#!/usr/bin/env bash
# Voice-test the web widget without a human: a separate Chrome whose "microphone" loops a WAV file.
# Usage: ./fake_mic_call.sh path/to/fakemic.wav [seconds_to_wait]
set -euo pipefail
WAV=$(realpath "$1"); WAIT=${2:-50}
TMP=${TMPDIR:-/tmp}/salon-fakemic; mkdir -p "$TMP"
CDP=~/.claude/skills/chrome-cdp/scripts/cdp.mjs

if ! curl -sf http://127.0.0.1:9333/json/version >/dev/null; then
  DISPLAY=${DISPLAY:-:1} XAUTHORITY=${XAUTHORITY:-/run/user/1000/gdm/Xauthority} nohup /opt/google/chrome/chrome \
    --user-data-dir="$TMP/profile" --remote-debugging-port=9333 --no-first-run --no-default-browser-check \
    --use-fake-ui-for-media-stream --use-fake-device-for-media-stream \
    "--use-file-for-fake-audio-capture=$WAV" --autoplay-policy=no-user-gesture-required about:blank \
    >"$TMP/chrome.log" 2>&1 &
  for _ in $(seq 1 20); do curl -sf http://127.0.0.1:9333/json/version >/dev/null && break; sleep 1; done
fi
WS=$(curl -s http://127.0.0.1:9333/json/version | python3 -c 'import sys,json;print(json.load(sys.stdin)["webSocketDebuggerUrl"].rsplit("/",1)[1])')
printf '9333\n/devtools/browser/%s\n' "$WS" >"$TMP/port"
export CDP_PORT_FILE="$TMP/port"
TAB=$("$CDP" open http://localhost:8090/ | grep -oE '[0-9A-F]{8}' | head -1)
sleep 4
"$CDP" eval "$TAB" '[...document.querySelectorAll("#dograh-widget-root button")].find(b=>/Talk to Agent/.test(b.innerText)).click(); "call started"'
sleep "$WAIT"
"$CDP" eval "$TAB" '[...document.querySelectorAll("#dograh-widget-root button")].find(b=>/End Call/.test(b.innerText))?.click(); "call ended"' || true
