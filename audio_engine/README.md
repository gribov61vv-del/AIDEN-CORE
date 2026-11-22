# AIDEN Audio Engine v0.1

Local-first prototype for Russian rap voice + an original synthesized boom-bap drum bed.

## Requirements
- Python 3 standard library
- `espeak-ng`
- `ffmpeg`
- `termux-media-player` (only when using `--play`)

## Render

```bash
cd ~/AIDEN-CORE
audio_engine/aiden_audio.py "Текст для исполнения." --bpm 92 --output audio_engine/renders/test.wav
```

Play locally on the Android device:

```bash
audio_engine/aiden_audio.py "Текст для исполнения." --bpm 92 --play
```

## Current limits
- Voice is eSpeak Russian TTS, not a cloned AIDEN voice.
- Drum track is synthesized from oscillators/noise; no commercial samples or existing song are used.
- v0.1 mixes voice and beat but does not yet align syllable stresses to musical bars or analyze a reference recording.
- Does not change WOV, PIKACHU, TRIAD, Android permissions, or startup services.


## Signal analysis

Analyze an existing PCM WAV file without installing Python packages:

```bash
python3 audio_engine/analyze_audio.py path/to/recording.wav
```

The analyzer reports duration, peak/RMS level, onset candidates and a heuristic BPM estimate. It does not claim to identify musical key or reliably separate kick/snare/voice yet.

## Speech recognition feedback

The existing Voice Gateway exposes one-shot Android speech recognition at:

```
POST http://127.0.0.1:8004/speech-to-text
Content-Type: application/json

{"confirm": true}
```

This explicitly opens a microphone recognition action and returns recognized text. It is not silent background listening and it does not transcribe an arbitrary rendered WAV file. For true playback-loopback transcription of AIDEN's own TTS, a native Android AudioPlaybackCapture service is required; Termux shell commands alone do not provide that permission/API path.

## Feedback loop status

Implemented locally:
1. Text -> Russian TTS WAV (eSpeak NG).
2. Original synthesized boom-bap percussion WAV.
3. FFmpeg mix -> WAV.
4. WAV -> signal/onset/BPM heuristic report.
5. User-triggered microphone speech-to-text through Voice Gateway.

Next engineering stage: timestamped syllable/stress alignment, improved beat tracking, and a native Android playback-capture bridge. Keep those separate from the existing WOV/PIKACHU call permissions.
