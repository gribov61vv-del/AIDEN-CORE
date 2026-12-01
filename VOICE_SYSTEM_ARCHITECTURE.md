# AIDEN VOICE SYSTEM — phone architecture

Status: local one-shot voice conversation is wired through the WOV gateway and AIDEN Control UI. Speech recognition and TTS are available on the configured Termux device. A real PSTN call or persistent always-on listener is a separate, unfinished feature.

## Current phone stack

- WOV: 127.0.0.1:8000
- PIKACHU: 127.0.0.1:8001
- TRIAD: 127.0.0.1:8002
- TinyLlama: 127.0.0.1:8003
- AIDEN Voice Gateway: 127.0.0.1:8004

## Implemented

- Voice Gateway binds to 127.0.0.1 and rejects non-loopback requests.
- One-shot speech recognition uses `termux-speech-to-text`; on the configured Google Play Termux build this is available without the separate Termux:API companion.
- Text-to-speech uses `termux-tts-speak` when present, with eSpeak/eSpeak NG as a fallback.
- WOV exposes `POST /voice/conversation`: confirmed STT -> WOV `/think` (TRIAD, then local model if required) -> confirmed TTS.
- WOV exposes `POST /voice/text-to-speech` and `POST /voice/speech-to-text`; both require explicit confirmation.
- AIDEN Control UI has a **Голосовой разговор** button. It asks the user before activating microphone recognition and speaking the answer.
- Android dialer handoff opens the system dialer with a prefilled number; the user presses Call.
- No microphone capture, audio playback or call action is triggered by GET requests or service startup.

## Important distinction: ChatGPT and local AIDEN

AIDEN Control is a local companion interface to the AIDEN/Termux stack. It does not inject messages into the ChatGPT app or share the ChatGPT conversation automatically. ChatGPT remains available in its own Android app; local AIDEN is a separate runtime and conversation history.

## Calling the same phone

The Motorola cannot place an ordinary SIM call to its own SIM number. If the goal is for AIDEN to ring this Motorola as a normal incoming mobile call, the call must originate elsewhere: a cloud telephony number, SIP trunk/PBX, or another phone. That remote provider must connect the call's audio stream to an AIDEN voice backend.

A local Termux service bound to 127.0.0.1 cannot receive provider webhooks directly. A robust topology is:
1. AIDEN/WOV/PIKACHU on the phone opens an authenticated outbound WSS connection to a remote call broker.
2. A telephony provider calls the user's mobile number over PSTN.
3. Provider media stream reaches the remote broker over WebSocket.
4. Broker relays audio/control over the phone's already-open outbound WSS connection.
5. AIDEN voice pipeline performs speech recognition, TRIAD/context routing, response generation and speech synthesis.
6. Provider plays the generated response into the call.

No public port needs to be opened on the phone. The remote broker needs HTTPS/WSS, authentication, call-state tracking and protected provider credentials.

## Independent transports

1. PSTN via cloud provider — Twilio, Vonage or Plivo; account, billing, verified caller ID and protected credentials required.
2. SIP trunk/PBX — Asterisk or FreeSWITCH; remote SIP trunk provides PSTN reachability and routes media to AIDEN.
3. SIP endpoint — phone or softphone registered to a SIP PBX.
4. WebRTC app-to-app — native AIDEN app receives a push notification and establishes encrypted media with a signaling/media service; not a normal cellular call.
5. Android dialer handoff — implemented local fallback; user manually confirms the call in the dialer.
6. Local LAN intercom — optional authenticated endpoint for devices on the same trusted network; does not reach PSTN by itself.

## Not yet complete

- Remote call broker and provider webhooks/media-stream adapter.
- Native AIDEN companion for push/VoIP and Android foreground-service lifecycle.
- Persistent wake-word listening; this requires a native foreground service and explicit microphone permission.
- Call-state callbacks and incoming-call handling.
- SIP/PBX/cloud provider credentials and adapters.
- End-to-end physical microphone/TTS acceptance test on the user's device; API status and mocked integration tests are not a substitute for that test.

## Safety and reliability

- Keep local APIs on 127.0.0.1.
- Outbound calls, microphone capture and TTS playback require explicit user confirmation.
- Never auto-call arbitrary contacts based only on inferred intent.
- Do not log full phone numbers or provider secrets.
- Keep cellular, SIP, PBX, cloud and WebRTC adapters independent.
- Distinguish dialer opened, call submitted, ringing, answered, busy and failed.
- Store provider credentials outside Git.

## Local API

- GET `/ping`
- GET `/status`
- GET `/providers`
- POST `/dial` with `{"target":"+380...", "confirm":true}`
- POST `/call` with `{"target":"+380...", "confirm":true}`
- POST `/speech-to-text` with `{"confirm":true}`
- POST `/text-to-speech` with `{"text":"...", "confirm":true}`
- POST WOV `/voice/conversation` with `{"confirm":true}`
