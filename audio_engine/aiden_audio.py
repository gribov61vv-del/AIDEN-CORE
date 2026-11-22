#!/usr/bin/env python3
"""AIDEN Audio Engine v0.1: local Russian voice + synthesized boom-bap beat.
Uses only Python stdlib plus espeak-ng and ffmpeg installed in Termux.
"""
from __future__ import annotations
import argparse, math, random, shutil, struct, subprocess, tempfile, wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "renders"
SR = 44100

def need(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise SystemExit(f"Missing executable: {name}")
    return path

def render_beat(path: Path, seconds: float, bpm: float = 92.0) -> None:
    """Create an original mono boom-bap drum loop; no samples or borrowed music."""
    total = max(1, int(seconds * SR))
    buf = [0.0] * total
    beat = 60.0 / bpm
    bar = beat * 4
    rng = random.Random(7641)
    def add_kick(t: float):
        start = int(t * SR); n = int(0.24 * SR)
        for j in range(min(n, total-start)):
            x = j / SR
            freq = 105.0 - 65.0 * min(1.0, x / 0.18)
            buf[start+j] += 0.92 * math.sin(2*math.pi*freq*x) * math.exp(-17*x)
    def add_snare(t: float):
        start = int(t * SR); n = int(0.18 * SR)
        for j in range(min(n, total-start)):
            x = j / SR
            noise = rng.uniform(-1, 1)
            tone = math.sin(2*math.pi*185*x)
            buf[start+j] += (0.34*noise + 0.12*tone) * math.exp(-22*x)
    def add_hat(t: float, accent: float):
        start = int(t * SR); n = int(0.045 * SR)
        for j in range(min(n, total-start)):
            x = j / SR
            buf[start+j] += accent * rng.uniform(-1,1) * math.exp(-75*x)
    bars = math.ceil(seconds / bar)
    for b in range(bars):
        base = b * bar
        for k in range(4):
            t = base + k*beat
            if k in (0, 2): add_kick(t)
            if k in (1, 3): add_snare(t)
        for h in range(8):
            add_hat(base + h*beat/2, 0.12 if h % 2 == 0 else 0.075)
        # A quiet extra kick before beat four gives the loop a human boom-bap push.
        add_kick(base + 2.75*beat)
    peak = max(0.001, max(abs(x) for x in buf))
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        frames = bytearray()
        for x in buf:
            v = max(-1.0, min(1.0, x / max(1.0, peak/0.82)))
            frames.extend(struct.pack('<h', int(v*32767)))
        wf.writeframes(frames)

def synthesize(text: str, bpm: float, speed: int, output: Path) -> Path:
    espeak = need('espeak-ng'); ffmpeg = need('ffmpeg')
    OUT.mkdir(parents=True, exist_ok=True)
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aiden_audio_') as td:
        td = Path(td); voice = td/'voice.wav'; beat = td/'beat.wav'
        subprocess.run([espeak, '-v', 'ru', '-s', str(speed), '-p', '38', '-a', '175', '-w', str(voice), text], check=True)
        with wave.open(str(voice), 'rb') as wf:
            duration = wf.getnframes() / wf.getframerate()
        render_beat(beat, duration + 1.2, bpm)
        subprocess.run([ffmpeg, '-y', '-i', str(voice), '-i', str(beat), '-filter_complex',
            '[0:a]volume=1.18[v];[1:a]volume=0.48[b];[v][b]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.94[out]',
            '-map', '[out]', '-ar', str(SR), '-ac', '2', str(output)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return output

def main():
    ap = argparse.ArgumentParser(description='AIDEN local rap voice + beat renderer')
    ap.add_argument('text', help='Russian text to perform')
    ap.add_argument('--bpm', type=float, default=92.0)
    ap.add_argument('--speed', type=int, default=150, help='espeak speech speed')
    ap.add_argument('--output', default=str(OUT/'aiden_rap.wav'))
    ap.add_argument('--play', action='store_true', help='play result through Termux media player')
    args = ap.parse_args()
    if not 55 <= args.bpm <= 180: ap.error('BPM must be between 55 and 180')
    if not 90 <= args.speed <= 260: ap.error('speed must be between 90 and 260')
    result = synthesize(args.text, args.bpm, args.speed, Path(args.output))
    print(f'RENDER_OK={result}')
    if args.play:
        player = need('termux-media-player')
        subprocess.run([player, 'play', str(result)], check=True)

if __name__ == '__main__': main()
