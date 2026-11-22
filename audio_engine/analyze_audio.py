#!/usr/bin/env python3
"""Dependency-free WAV analysis: level envelope, onset estimate and beat candidates."""
from __future__ import annotations
import argparse, array, json, math, wave
from pathlib import Path

def analyze(path: Path):
    with wave.open(str(path), "rb") as w:
        channels, width, rate, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(frames)
    if width not in (1, 2, 3, 4):
        raise ValueError("Only PCM WAV with 8/16/24/32-bit samples is supported")
    step = width * channels
    mono = []
    for i in range(0, len(raw)-step+1, step):
        vals=[]
        for c in range(channels):
            b=raw[i+c*width:i+(c+1)*width]
            if width == 1: v=(b[0]-128)/128
            elif width == 2: v=int.from_bytes(b,'little',signed=True)/32768
            elif width == 3:
                n=int.from_bytes(b,'little',signed=False)
                if n & 0x800000: n-=1<<24
                v=n/8388608
            else: v=int.from_bytes(b,'little',signed=True)/2147483648
            vals.append(v)
        mono.append(sum(vals)/len(vals))
    duration=len(mono)/rate if rate else 0
    # 10 ms RMS envelope; this also gives a compact signal summary.
    hop=max(1, rate//100)
    env=[]
    for i in range(0,len(mono),hop):
        chunk=mono[i:i+hop]
        if chunk: env.append(math.sqrt(sum(x*x for x in chunk)/len(chunk)))
    peak=max((abs(x) for x in mono), default=0)
    rms=math.sqrt(sum(x*x for x in mono)/max(1,len(mono)))
    # Onsets from positive RMS rises above a robust floor; minimum spacing 90 ms.
    floor=max(0.008, rms*0.55)
    onsets=[]
    for i in range(2,len(env)-2):
        if env[i] > floor and env[i] > env[i-1]*1.45 and env[i] >= env[i+1]:
            t=i*0.01
            if not onsets or t-onsets[-1] >= 0.09: onsets.append(t)
    # Estimate pulse by autocorrelation of onset intervals, robustly binned.
    intervals=[b-a for a,b in zip(onsets,onsets[1:]) if 0.22 <= b-a <= 1.2]
    bpm=None
    if intervals:
        candidates=[]
        for iv in intervals:
            for mult in (1,2,3,4):
                v=60*mult/iv
                if 55 <= v <= 180: candidates.append(v)
        if candidates:
            candidates.sort()
            bpm=round(candidates[len(candidates)//2],1)
    return {"file":str(path),"sample_rate":rate,"channels":channels,"duration_seconds":round(duration,3),
            "peak":round(peak,4),"rms":round(rms,4),"onset_count":len(onsets),
            "onset_times_seconds":[round(x,3) for x in onsets[:80]],"estimated_bpm":bpm,
            "note":"BPM is a heuristic onset estimate, not a guaranteed musical-tempo/key detector."}

def main():
    p=argparse.ArgumentParser(); p.add_argument("wav"); a=p.parse_args()
    print(json.dumps(analyze(Path(a.wav)),ensure_ascii=False,indent=2))
if __name__=="__main__": main()
