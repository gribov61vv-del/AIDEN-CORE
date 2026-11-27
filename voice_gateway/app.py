#!/usr/bin/env python3
"""AIDEN Voice Gateway — loopback-only Termux bridge.

No call or microphone action is started by GET requests. Outbound actions
require explicit POST confirmation. The server binds to 127.0.0.1.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from flask import Flask, jsonify, request

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.mimetype = "application/json; charset=utf-8"

HOST = "127.0.0.1"
PORT = int(os.environ.get("AIDEN_VOICE_PORT", "8004"))
CALL_BIN = shutil.which("termux-telephony-call")
STT_BIN = shutil.which("termux-speech-to-text")
REC_BIN = shutil.which("termux-microphone-record")
AM_BIN = shutil.which("am") or "/system/bin/am"
BARESIP_BIN = shutil.which("baresip")
ASTERISK_BIN = shutil.which("asterisk")
TTS_BIN = shutil.which("termux-tts-speak")
ESPEAK_BIN = shutil.which("espeak") or shutil.which("espeak-ng")
PM_BIN = shutil.which("pm") or "/system/bin/pm"
GOOGLE_PLAY_BUILTIN_STT = os.environ.get("TERMUX_VERSION", "").startswith("googleplay.")


def _termux_api_companion_installed():
    try:
        result = subprocess.run([PM_BIN, "path", "com.termux.api"],
                                capture_output=True, text=True, timeout=3, check=False)
        return result.returncode == 0 and "package:" in result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


API_APP_INSTALLED = _termux_api_companion_installed()
STT_AVAILABLE = bool(STT_BIN and (API_APP_INSTALLED or GOOGLE_PLAY_BUILTIN_STT))


def _loopback_only():
    return request.remote_addr in ("127.0.0.1", "::1")


@app.before_request
def restrict_to_loopback():
    if not _loopback_only():
        return jsonify({"status": "denied", "error": "loopback_only"}), 403


def _providers():
    return [
        {"id": "android_dialer", "kind": "cellular_handoff",
         "status": "available" if AM_BIN else "missing",
         "description": "Opens Android dialer with the number filled in; user presses Call."},
        {"id": "android_telephony", "kind": "cellular",
         "status": "available" if CALL_BIN and API_APP_INSTALLED else ("companion_missing" if CALL_BIN else "command_missing"),
         "description": "Direct SIM call through Termux:API; the matching Android companion app and phone permission are required."},
        {"id": "android_speech", "kind": "speech_to_text",
         "status": "available" if STT_AVAILABLE else ("companion_missing" if STT_BIN else "command_missing"),
         "description": "One-shot speech recognition; supported by the Google Play Termux build or Termux:API companion."},
        {"id": "sip_baresip", "kind": "sip", "status": "installed" if BARESIP_BIN else "not_installed",
         "description": "Future SIP adapter; requires SIP account and configured client."},
        {"id": "pbx_asterisk", "kind": "pbx", "status": "installed" if ASTERISK_BIN else "not_installed",
         "description": "Future Asterisk/PBX adapter; requires server and trunk configuration."},
        {"id": "cloud_twilio", "kind": "cloud", "status": "not_configured",
         "description": "Optional provider adapter; requires account, verified caller ID and protected credentials."},
        {"id": "cloud_vonage", "kind": "cloud", "status": "not_configured",
         "description": "Optional provider adapter; requires account, verified caller ID and protected credentials."},
        {"id": "cloud_plivo", "kind": "cloud", "status": "not_configured",
         "description": "Optional provider adapter; requires account, verified caller ID and protected credentials."},
        {"id": "webrtc_sip", "kind": "internet_voice", "status": "planned",
         "description": "Future app-to-app voice path; requires signaling, media and Android foreground service."},
        {"id": "aiden_native_call", "kind": "android_companion", "status": "planned",
         "description": "Native AIDEN bridge with runtime CALL_PHONE permission and visible user confirmation."},
    ]


@app.get("/ping")
def ping():
    return jsonify({"status": "ok", "service": "AIDEN-VOICE-GATEWAY", "host": HOST, "port": PORT})


@app.get("/status")
def status():
    return jsonify({
        "status": "ok", "service": "AIDEN-VOICE-GATEWAY",
        "bind": HOST, "port": PORT,
        "termux_api_companion": API_APP_INSTALLED,
        "google_play_builtin_stt": GOOGLE_PLAY_BUILTIN_STT,
        "android_dialer": bool(AM_BIN),
        "cellular_call": bool(CALL_BIN and API_APP_INSTALLED),
        "speech_to_text": STT_AVAILABLE,
        "text_to_speech": bool(TTS_BIN or ESPEAK_BIN),
        "text_to_speech_engine": "termux-tts-speak" if TTS_BIN else ("espeak" if ESPEAK_BIN else None),
        "microphone_record_command": bool(REC_BIN),
        "sip_client": bool(BARESIP_BIN), "pbx_client": bool(ASTERISK_BIN),
        "outbound_call_requires_explicit_confirmation": True,
        "providers": _providers(),
    })


@app.get("/providers")
def providers():
    return jsonify({"providers": _providers()})


@app.post("/text-to-speech")
def text_to_speech():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Воспроизведение речи требует явного действия пользователя."}), 409
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"status": "error", "error": "empty_text"}), 400
    if len(text) > 1200:
        return jsonify({"status": "error", "error": "text_too_long", "max_chars": 1200}), 413
    command = [TTS_BIN, text] if TTS_BIN else ([ESPEAK_BIN, text] if ESPEAK_BIN else None)
    if command is None:
        return jsonify({"status": "unavailable", "error": "tts_engine_not_installed"}), 503
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except subprocess.TimeoutExpired:
        return jsonify({"status": "error", "error": "text_to_speech_timeout"}), 504
    if result.returncode != 0:
        return jsonify({"status": "error", "error": "text_to_speech_failed",
                        "details": (result.stderr or result.stdout)[-400:]}), 502
    return jsonify({"status": "ok", "engine": "termux-tts-speak" if TTS_BIN else "espeak",
                    "characters": len(text), "message": "Текст передан системе синтеза речи."})


def _normalize_number(raw):
    number = re.sub(r"[\s()\-]", "", str(raw).strip())
    return number if re.fullmatch(r"\+?[0-9]{5,20}", number) else None


@app.post("/dial")
def dial():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Открытие номеронабирателя требует явного подтверждения."}), 409
    number = _normalize_number(data.get("target", ""))
    if not number:
        return jsonify({"status": "error", "error": "invalid_phone_number"}), 400
    try:
        result = subprocess.run([AM_BIN, "start", "-a", "android.intent.action.DIAL",
                                 "-d", "tel:" + number],
                                capture_output=True, text=True, timeout=10, check=False)
    except subprocess.TimeoutExpired:
        return jsonify({"status": "error", "error": "android_dialer_timeout"}), 504
    if result.returncode != 0:
        return jsonify({"status": "error", "error": "android_dialer_failed",
                        "details": (result.stderr or result.stdout)[-300:]}), 502
    return jsonify({"status": "dialer_opened", "provider": "android_dialer",
                    "target_masked": number[-4:].rjust(len(number), "*"),
                    "message": "Номер открыт в системном номеронабирателе. Пользователь сам нажимает кнопку вызова."})


@app.post("/call")
def call():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Повторите запрос с confirm=true после явного подтверждения вызова."}), 409
    if not CALL_BIN:
        return jsonify({"status": "unavailable", "error": "termux-telephony-call_not_installed"}), 503
    if not API_APP_INSTALLED:
        return jsonify({"status": "unavailable", "error": "termux_api_companion_not_installed"}), 503
    number = _normalize_number(data.get("target", ""))
    if not number:
        return jsonify({"status": "error", "error": "invalid_phone_number"}), 400
    try:
        result = subprocess.run([CALL_BIN, number], capture_output=True, text=True, timeout=20, check=False)
    except subprocess.TimeoutExpired:
        return jsonify({"status": "error", "error": "telephony_command_timeout"}), 504
    if result.returncode != 0:
        return jsonify({"status": "error", "error": "telephony_call_failed",
                        "details": (result.stderr or result.stdout)[-500:]}), 502
    return jsonify({"status": "submitted", "provider": "android_telephony",
                    "target_masked": number[-4:].rjust(len(number), "*"),
                    "message": "Команда передачи вызова отправлена Android. Факт соединения проверяется телефоном."})


@app.post("/speech-to-text")
def speech_to_text():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Запуск микрофона требует явного действия пользователя."}), 409
    if not STT_BIN:
        return jsonify({"status": "unavailable", "error": "termux-speech-to-text_not_installed"}), 503
    if not STT_AVAILABLE:
        return jsonify({"status": "unavailable", "error": "termux_api_companion_not_installed"}), 503
    try:
        result = subprocess.run([STT_BIN], capture_output=True, text=True, timeout=90, check=False)
    except subprocess.TimeoutExpired:
        return jsonify({"status": "error", "error": "speech_recognition_timeout"}), 504
    if result.returncode != 0:
        return jsonify({"status": "error", "error": "speech_recognition_failed",
                        "details": (result.stderr or result.stdout)[-500:]}), 502
    return jsonify({"status": "ok", "text": result.stdout.strip(), "engine": "termux-speech-to-text"})


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, threaded=True)
