import unittest
from unittest.mock import patch
import voice_gateway.app as gateway


class VoiceGatewayTests(unittest.TestCase):
    def test_ping_is_local_service(self):
        response = gateway.app.test_client().get("/ping")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["service"], "AIDEN-VOICE-GATEWAY")

    def test_call_requires_explicit_confirmation(self):
        response = gateway.app.test_client().post("/call", json={"target": "+380501234567"})
        self.assertEqual(response.status_code, 409)

    def test_call_rejects_invalid_number(self):
        with patch.object(gateway, "CALL_BIN", "/mock/termux-telephony-call"), \
             patch.object(gateway, "API_APP_INSTALLED", True):
            response = gateway.app.test_client().post(
                "/call", json={"target": "not-a-number", "confirm": True})
        self.assertEqual(response.status_code, 400)

    def test_call_invokes_termux_only_after_confirmation(self):
        with patch.object(gateway, "CALL_BIN", "/mock/termux-telephony-call"), \
             patch.object(gateway, "API_APP_INSTALLED", True), \
             patch.object(gateway.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = ""
            run.return_value.stderr = ""
            response = gateway.app.test_client().post(
                "/call", json={"target": "+380501234567", "confirm": True})
        self.assertEqual(response.status_code, 200)
        run.assert_called_once_with(
            ["/mock/termux-telephony-call", "+380501234567"],
            capture_output=True, text=True, timeout=20, check=False)

    def test_call_blocked_when_android_companion_missing(self):
        with patch.object(gateway, "CALL_BIN", "/mock/termux-telephony-call"), \
             patch.object(gateway, "API_APP_INSTALLED", False):
            response = gateway.app.test_client().post(
                "/call", json={"target": "+380501234567", "confirm": True})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error"], "termux_api_companion_not_installed")

    def test_dialer_requires_confirmation(self):
        response = gateway.app.test_client().post("/dial", json={"target": "+380501234567"})
        self.assertEqual(response.status_code, 409)

    def test_dialer_validates_number(self):
        with patch.object(gateway.subprocess, "run") as run:
            response = gateway.app.test_client().post(
                "/dial", json={"target": "bad", "confirm": True})
        self.assertEqual(response.status_code, 400)
        run.assert_not_called()

    def test_speech_requires_explicit_confirmation(self):
        response = gateway.app.test_client().post("/speech-to-text", json={})
        self.assertEqual(response.status_code, 409)

    def test_tts_requires_explicit_confirmation(self):
        response = gateway.app.test_client().post("/text-to-speech", json={"text": "Привет"})
        self.assertEqual(response.status_code, 409)

    def test_tts_rejects_empty_and_oversized_text(self):
        client = gateway.app.test_client()
        self.assertEqual(client.post("/text-to-speech", json={"confirm": True, "text": ""}).status_code, 400)
        self.assertEqual(client.post("/text-to-speech", json={"confirm": True, "text": "x" * 1201}).status_code, 413)

    def test_tts_calls_installed_engine_after_confirmation(self):
        with (patch.object(gateway, "TTS_BIN", "/mock/termux-tts-speak"),
              patch.object(gateway.subprocess, "run") as run):
            run.return_value.returncode = 0
            run.return_value.stdout = ""
            run.return_value.stderr = ""
            response = gateway.app.test_client().post(
                "/text-to-speech", json={"text": "Проверка", "confirm": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["engine"], "termux-tts-speak")
        run.assert_called_once_with(
            ["/mock/termux-tts-speak", "Проверка"],
            capture_output=True, text=True, timeout=30, check=False)

    def test_speech_blocked_without_supported_backend(self):
        with patch.object(gateway, "STT_BIN", "/mock/termux-speech-to-text"), \
             patch.object(gateway, "STT_AVAILABLE", False):
            response = gateway.app.test_client().post(
                "/speech-to-text", json={"confirm": True})
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
