#!/data/data/com.termux/files/usr/bin/bash
# AIDEN canonical safe launcher: one owner for the core stack + voice gateway.
# Existing healthy services are preserved; no broad process-kill commands.
set -u

CORE="$HOME/AIDEN-CORE"
PRIMARY="$HOME/AIDEN_FINAL_BUILD/bin/START_ALL.sh"
VOICE="$CORE/voice_gateway/start.sh"

if [ ! -f "$PRIMARY" ]; then
  echo "AIDEN primary launcher missing: $PRIMARY"
  exit 2
fi
if [ ! -f "$VOICE" ]; then
  echo "AIDEN voice launcher missing: $VOICE"
  exit 2
fi

echo "=== AIDEN UNIFIED START ==="
bash "$PRIMARY"
core_rc=$?

echo
echo "=== VOICE GATEWAY ==="
bash "$VOICE"
voice_rc=$?

echo
echo "=== FINAL HEALTH ==="
overall=0
for item in "WOV|8000|ping" "PIKACHU|8001|ping" "TRIAD|8002|ping" "LLAMA|8003|health" "VOICE|8004|ping"; do
  IFS='|' read -r name port endpoint <<< "$item"
  if curl -fsS --max-time 3 "http://127.0.0.1:$port/$endpoint" >/dev/null 2>&1; then
    echo "$name: HEALTHY ($port)"
  else
    echo "$name: OFFLINE ($port)"
    overall=1
  fi
done

[ "$core_rc" -eq 0 ] || overall=1
[ "$voice_rc" -eq 0 ] || overall=1
echo "Logs: $CORE/logs and $HOME/AIDEN_FINAL_BUILD/logs"
exit "$overall"
