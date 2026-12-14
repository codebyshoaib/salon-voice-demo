#!/usr/bin/env bash
# Record a simulated booking call and render it to an MP4.
# Needs: Dograh running with the agent built (README steps 1-5), ffmpeg, google-chrome-stable.
# Usage: demo/recorder/record.sh [out.mp4]    (default: demo/salon-demo-call.mp4)
# Makes a real Cal.com booking; the script cancels it at the end.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
OUT=$(realpath -m "${1:-$ROOT/demo/salon-demo-call.mp4}")
SRV=; CHROME=; WORK=$(mktemp -d); trap 'kill $SRV $CHROME 2>/dev/null || true; rm -rf "$WORK"' EXIT
API=http://127.0.0.1:8000/api/v1; DKEY=$(cat "$ROOT/dograh/.dograh_key"); CKEY=$(cat "$ROOT/dograh/.cal_key")
WID=$(curl -sf "$API/workflow/fetch" -H "X-API-Key: $DKEY" | python3 -c 'import sys,json;print(next(w["id"] for w in json.load(sys.stdin) if w["name"]=="Salon receptionist (demo)"))')

# 1. Caller clips in a second Piper voice.
cp "$HERE/caller-lines.tsv" "$HERE/driver.js" "$WORK/"
i=0; while IFS=$'\t' read -r _ line; do i=$((i+1))
  curl -sf -o "$WORK/caller$i.wav" http://127.0.0.1:8100/v1/audio/speech -H 'content-type: application/json' \
    -d "$(python3 -c 'import json,sys;print(json.dumps({"model":"speaches-ai/piper-en_GB-cori-medium","voice":"en_GB-cori-medium","input":sys.argv[1],"response_format":"wav","speed":0.9}))' "$line")"
done < "$HERE/caller-lines.tsv"

# 2. The salon page with a one-day widget token and the simulated caller.
TOKEN=$(curl -sf -X POST "$API/workflow/$WID/embed-token" -H "X-API-Key: $DKEY" -H 'content-type: application/json' \
  -d '{"allowed_domains":["localhost","127.0.0.1"],"usage_limit":20,"expires_in_days":1}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
sed -e 's|<style>|<script src="driver.js"></script>\n<style>|' -e "s|PASTE_YOUR_EMBED_TOKEN|$TOKEN|" "$ROOT/site/index.html" > "$WORK/index.html"

# 3. Serve it and let Chrome make the call (the page clicks "Talk to Agent" itself).
python3 "$HERE/serve.py" "$WORK" 2>/dev/null & SRV=$!
sleep 1
# A visible window: headless Chrome was tried only before the token limit was fixed; not retested.
google-chrome-stable --no-first-run --no-default-browser-check --user-data-dir="$WORK/profile" --use-fake-ui-for-media-stream \
  --autoplay-policy=no-user-gesture-required --window-size=1100,800 http://localhost:8090/ >/dev/null 2>&1 & CHROME=$!
echo "Call running in a Chrome window (about 2 minutes). Leave it alone until it closes..."
for _ in $(seq 1 100); do [ -f "$WORK/out_log.json" ] && break; sleep 3; done
[ -f "$WORK/out_log.json" ] || { echo "No recording after 5 minutes; check Dograh's run logs." >&2; exit 1; }

# 4. Transcript from Dograh, the video, then cancel the test booking.
RID=$(curl -sf "$API/workflow/$WID/runs?page=1" -H "X-API-Key: $DKEY" | python3 -c 'import sys,json;d=json.load(sys.stdin);r=d.get("runs",d.get("items",d));print(max(x["id"] for x in r))')
curl -sf "$API/workflow/$WID/runs/$RID" -H "X-API-Key: $DKEY" > "$WORK/run.json"
python3 "$HERE/make_video.py" "$WORK" "$OUT"
python3 - "$WORK/run.json" <<'EOF' | while read -r uid; do
import json, sys
for m in json.load(open(sys.argv[1]))["logs"]["conversation"]:
    c = m.get("content")
    if m["role"] == "tool" and '"uid"' in str(c):
        print((json.loads(c) if isinstance(c, str) else c)["data"]["data"]["uid"])
EOF
  curl -sf -X POST "https://api.cal.com/v2/bookings/$uid/cancel" -H "Authorization: Bearer $CKEY" -H "cal-api-version: 2024-08-13" \
    -H 'content-type: application/json' -d '{"cancellationReason":"demo recording"}' >/dev/null && echo "Cancelled test booking $uid"
done
echo "Transcript: run $RID in Dograh. Watch the video before sharing: a misheard line can derail the script."
