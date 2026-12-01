"""Tests for the explicit WOV -> speech recognition -> TRIAD -> TTS route."""
from servers.wov import api as wov


def test_voice_conversation_requires_confirmation():
    calls = []
    original = wov.voice_gateway_request
    wov.voice_gateway_request = lambda *args, **kwargs: calls.append(args) or ({}, 200)
    try:
        response = wov.app.test_client().post("/voice/conversation", json={})
        assert response.status_code == 409
        assert calls == []
    finally:
        wov.voice_gateway_request = original


def test_voice_conversation_runs_stt_think_and_tts():
    calls = []
    original_voice = wov.voice_gateway_request
    original_triad = wov.triad_request

    def fake_voice(path, payload=None):
        calls.append((path, payload))
        if path == "/speech-to-text":
            return {"status": "ok", "text": "Сколько будет два плюс два?"}, 200
        if path == "/text-to-speech":
            return {"status": "ok", "engine": "mock"}, 200
        raise AssertionError(path)

    def fake_triad(path, payload=None, request_id=None):
        return {
            "request_id": request_id,
            "answer": "4",
            "calculation": {"exact": True, "result": 4},
            "trace": [],
        }

    wov.voice_gateway_request = fake_voice
    wov.triad_request = fake_triad
    try:
        response = wov.app.test_client().post(
            "/voice/conversation", json={"confirm": True})
        assert response.status_code == 200, response.get_json()
        body = response.get_json()
        assert body["heard"] == "Сколько будет два плюс два?"
        assert body["answer"] == "4"
        assert [item[0] for item in calls] == [
            "/speech-to-text", "/text-to-speech"]
    finally:
        wov.voice_gateway_request = original_voice
        wov.triad_request = original_triad


def test_voice_conversation_stops_when_speech_input_fails():
    calls = []
    original_voice = wov.voice_gateway_request
    wov.voice_gateway_request = lambda path, payload=None: (
        calls.append(path) or ({"status": "unavailable"}, 503))
    try:
        response = wov.app.test_client().post(
            "/voice/conversation", json={"confirm": True})
        assert response.status_code == 503
        assert response.get_json()["status"] == "speech_input_failed"
        assert calls == ["/speech-to-text"]
    finally:
        wov.voice_gateway_request = original_voice
