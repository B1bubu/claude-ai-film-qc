#!/usr/bin/env python3
"""Audio RMS + mid-band energy check on decoded PCM.

Rules (see docs/qc-rules.md):
  * RMS per 0.5 s window on the raw take; a window < 0.02 in the middle of
    an action shot is an audio hole -> regenerate the take.
  * Generated audio often piles energy at 100-200 Hz and sounds weak on
    phone speakers. A good take needs clear mid-band (400-800 Hz) energy.

Usage:
    python audio_rms_check.py video.mp4 [--json]
Exit codes: 0 = PASS, 1 = FAIL, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

import numpy as np

SAMPLE_RATE = 48000
WINDOW_SECONDS = 0.5
RMS_THRESHOLD = 0.02
MIDBAND_LOW = 400.0
MIDBAND_HIGH = 800.0


def decode_pcm_mono(path: str, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Decode the first audio stream to mono float32 PCM via ffmpeg pipe."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", path,
        "-vn", "-ac", "1", "-ar", str(sample_rate),
        "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {proc.stderr.decode(errors='replace').strip()}")
    samples = np.frombuffer(proc.stdout, dtype=np.float32).copy()
    return samples


def rms_windows(samples: np.ndarray, sample_rate: int, window_seconds: float = WINDOW_SECONDS) -> list[float]:
    """RMS of each non-overlapping window.

    A trailing partial window shorter than half a window is dropped: AAC
    priming/padding adds a few milliseconds of near-silence at the tail, and
    judging a 0.014 s sliver as a full 0.5 s window would false-FAIL every
    clean take. A partial window of at least half length is kept.
    """
    size = int(round(sample_rate * window_seconds))
    if size <= 0 or len(samples) == 0:
        return []
    values: list[float] = []
    for start in range(0, len(samples), size):
        chunk = samples[start:start + size]
        if len(chunk) < size / 2:
            continue
        values.append(float(np.sqrt(np.mean(np.square(chunk.astype(np.float64))))))
    return values


def midband_ratio(window: np.ndarray, sample_rate: int) -> float:
    """Fraction of spectral energy in the 400-800 Hz mid-band (0..1)."""
    if len(window) < 16:
        return 0.0
    spectrum = np.abs(np.fft.rfft(window.astype(np.float64))) ** 2
    freqs = np.fft.rfftfreq(len(window), d=1.0 / sample_rate)
    total = float(np.sum(spectrum))
    if total <= 0:
        return 0.0
    band = float(np.sum(spectrum[(freqs >= MIDBAND_LOW) & (freqs <= MIDBAND_HIGH)]))
    return band / total


def check(path: str) -> dict:
    samples = decode_pcm_mono(path)
    if len(samples) == 0:
        raise RuntimeError("no audio samples decoded (missing audio stream?)")
    rms = rms_windows(samples, SAMPLE_RATE)
    size = int(round(SAMPLE_RATE * WINDOW_SECONDS))
    windows = []
    flagged = []
    for i, value in enumerate(rms):
        chunk = samples[i * size:(i + 1) * size]
        entry = {
            "window": i,
            "start_time": round(i * WINDOW_SECONDS, 3),
            "end_time": round((i + 1) * WINDOW_SECONDS, 3),
            "rms": round(value, 5),
            "midband_ratio": round(midband_ratio(chunk, SAMPLE_RATE), 4),
        }
        windows.append(entry)
        if value < RMS_THRESHOLD:
            flagged.append(entry)
    overall_midband = midband_ratio(samples, SAMPLE_RATE)
    verdict = "FAIL" if flagged else "PASS"
    return {
        "check": "audio_rms_check",
        "file": path,
        "sample_rate": SAMPLE_RATE,
        "window_seconds": WINDOW_SECONDS,
        "rms_threshold": RMS_THRESHOLD,
        "decoded_seconds": round(len(samples) / SAMPLE_RATE, 3),
        "overall_midband_ratio": round(overall_midband, 4),
        "windows": windows,
        "flagged_windows": flagged,
        "verdict": verdict,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audio RMS per 0.5 s + mid-band energy check.")
    parser.add_argument("video", help="input video file")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    args = parser.parse_args(argv)
    try:
        result = check(args.video)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"audio_rms_check: {result['verdict']}  "
              f"({len(result['windows'])} windows, mid-band ratio {result['overall_midband_ratio']})")
        for w in result["flagged_windows"]:
            print(f"  LOW RMS window {w['window']}: {w['start_time']}s-{w['end_time']}s rms={w['rms']} (<{RMS_THRESHOLD})")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
