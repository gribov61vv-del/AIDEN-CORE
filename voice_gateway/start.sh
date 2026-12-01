#!/data/data/com.termux/files/usr/bin/bash
set -u
ROOT="$HOME/AIDEN-CORE"
LOG="$ROOT/logs"
mkdir -p "$LOG"
if curl -fsS --max-time 1 http://127.0.0.1:8004/ping >/dev/null 2>&1; then
  echo "AIDEN VOICE: already healthy on 8004"
  exit 0
fi
nohup python "$ROOT/voice_gateway/app.py" >>"$LOG/voice_gateway.log" 2>&1 &
echo $! > "$LOG/voice_gateway.pid"
sleep 1
curl -fsS --max-time 2 http://127.0.0.1:8004/ping
