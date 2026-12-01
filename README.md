# AIDEN-CORE

Local-first assistant project for Android/Termux: WOV gateway, TRIAD reasoning, PIKACHU memory/chat, TinyLlama runtime, Symbiosis workers, bounded HANDS actions, and a local voice gateway.

## Current phone runtime

The active runtime is kept separately under `$HOME/AIDEN_FINAL_BUILD`. The repository does not yet contain every model/runtime asset, so a fresh clone alone is not a complete deployment.

On the configured phone, start the local stack with:

```sh
cd ~/AIDEN-CORE
bash ./start.sh
```

The launcher delegates to the existing AIDEN_FINAL_BUILD primary launcher, starts the loopback-only voice gateway, then checks the services. It does not broadly kill Python processes.

Local endpoints:

| Service | Address |
|---|---|
| WOV | `127.0.0.1:8000` |
| PIKACHU | `127.0.0.1:8001` |
| TRIAD | `127.0.0.1:8002` |
| Local model server | `127.0.0.1:8003` |
| Voice Gateway | `127.0.0.1:8004` |

## AIDEN Control Android app

- Package: `local.aiden.aiden_control`
- Source snapshot: `apps/aiden_control/`
- Builder: `hands/apk_builder.py`
- Web UI: `servers/wov/webui/index.html`
- The native WebView loads only `http://127.0.0.1:8000/ui`.
- The app does not start Termux services; the local stack must already be running.
- APKs are locally debug-signed and installation is manual.

Build on the configured Termux device:

```sh
python3 -m hands.apk_builder build aiden_control
```

The APK is written to `$HOME/storage/downloads/aiden_control.apk`.

## Local voice path

The AIDEN Control UI has a **Голосовой разговор** action. After the user confirms, the local pipeline performs one-shot speech recognition, sends recognized text through WOV `/think` (TRIAD with the local model when needed), then passes the answer to the local TTS engine.

- `GET /voice/status` reports STT/TTS availability.
- `POST /voice/conversation` requires `{"confirm": true}`.
- `POST /voice/text-to-speech` requires `{"confirm": true, "text": "..."}`.
- The gateway binds to `127.0.0.1`; it rejects non-loopback requests.
- Microphone capture and audio playback are user-triggered, never started by GET or service boot.

This is a local AIDEN companion, not a bridge that injects messages into the ChatGPT app. ChatGPT remains available in its own Android app.

## Tests

```sh
python3 -m pytest -q voice_gateway/test_app.py hands/test_apk_builder.py hands/test_controller.py servers/wov/test_voice_routes.py
```

The local TinyLlama path is experimental; API availability does not by itself guarantee answer quality or TRIAD verification.


## ChatGPT ↔ AIDEN bridge

The configured phone can be reached from the current ChatGPT conversation through the authenticated Desktop Commander Remote connection. This is a tool-mediated bridge, not access to ChatGPT's private app session or hidden model internals.

Run the local bridge from Termux by sending one JSON object on stdin:

```sh
printf '%s\\n' '{"message":"Привет, Айден"}' | python3 ~/AIDEN-CORE/bin/chatgpt_bridge.py
```

The bridge routes the message through WOV `/think`, returns the result to the caller, and stores both sides in Pikachu's SQLite memory with bridge labels. WOV returns exact TRIAD calculations directly; sufficiently matched local memory records are returned unchanged; otherwise the raw question is sent to the experimental TinyLlama model. It binds only to the phone's loopback services and requires no cloud API key. The current ChatGPT conversation can invoke it through the already-connected Desktop Commander Remote tool.

Limitations:
- It does not inject messages into the ChatGPT Android app or synchronize other ChatGPT chats.
- `answer_verified=true` is currently reserved for exact TRIAD calculations. Memory retrieval and model-generated answers are not semantically verified.
- TinyLlama is weak on Russian general-knowledge questions; API availability does not imply answer quality. Treat its output as experimental. Russian general questions on WOV `/think` now return TRIAD's no-evidence response by default; pass `experimental_model: true` only when deliberately testing the unverified model. The direct `/aiden` route remains experimental.
- The AIDEN Control APK remains a separate local WebView companion and must be installed by the user through Android's package installer.


Quick local command-line entry point:

```sh
~/AIDEN-CORE/bin/aiden-bridge "Привет, Айден"
```

This invokes the same ChatGPT-to-AIDEN bridge and records the exchange in Pikachu memory.
