#!/usr/bin/env python3
"""ChatGPT <-> local AIDEN bridge.

Input: one JSON object on stdin, e.g. {"message":"Привет, Айден"}.
Routes through WOV /think (TRIAD + local inference), then stores both
sides in Pikachu's SQLite conversation memory. Loopback only; no API key.
"""
import json
import sqlite3
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
DB = HOME / "AIDEN-CORE" / "pikachu" / "data" / "pikachu_memory.sqlite3"
URL = "http://127.0.0.1:8000/think"
MAX_MESSAGE = 4000


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"status": "error", "error": "stdin_must_be_json"}, ensure_ascii=False))
        return 2

    message = str(payload.get("message", "")).strip()
    if not message:
        print(json.dumps({"status": "error", "error": "message_required"}, ensure_ascii=False))
        return 2
    if len(message) > MAX_MESSAGE:
        print(json.dumps({"status": "error", "error": "message_too_long", "max_chars": MAX_MESSAGE}, ensure_ascii=False))
        return 2

    body = json.dumps({"message": message}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        URL, data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=100) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": "aiden_unavailable", "detail": type(exc).__name__}, ensure_ascii=False))
        return 1

    answer = str(result.get("answer", "")).strip()
    if result.get("status") != "ok" or not answer:
        print(json.dumps({"status": "error", "error": "aiden_returned_no_answer", "result": result}, ensure_ascii=False))
        return 1

    if not DB.is_file():
        print(json.dumps({"status": "error", "error": "pikachu_memory_db_missing"}, ensure_ascii=False))
        return 1

    now = datetime.now(timezone.utc).isoformat()
    try:
        with sqlite3.connect(DB, timeout=5) as con:
            con.execute(
                "INSERT INTO messages(role,content,created_at) VALUES(?,?,?)",
                ("user", "[CHATGPT_BRIDGE] " + message, now),
            )
            con.execute(
                "INSERT INTO messages(role,content,created_at) VALUES(?,?,?)",
                ("assistant", "[AIDEN via ChatGPT bridge] " + answer, now),
            )
    except sqlite3.Error as exc:
        print(json.dumps({"status": "error", "error": "memory_write_failed", "detail": type(exc).__name__, "answer": answer}, ensure_ascii=False))
        return 1

    print(json.dumps({
        "status": "ok",
        "bridge": "ChatGPT -> Desktop Commander -> WOV -> TRIAD/TinyLlama -> Pikachu memory -> ChatGPT",
        "engine": result.get("engine"),
        "answer": answer,
        "memory_saved": True,
        "request_id": result.get("request_id"),
        "answer_verified": result.get("answer_verified", False),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
