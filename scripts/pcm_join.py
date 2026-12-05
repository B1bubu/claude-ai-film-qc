#!/usr/bin/env python3
"""Sample-exact audio join at the PCM layer.

NEVER join audio with the concat demuxer + re-encode when input sample rates
differ (e.g. 32 kHz vs 96 kHz): the 32 kHz segments lose their audio
entirely. Instead:

  1. Decode every input's audio to WAV 48 kHz stereo.
  2. Concatenate the PCM samples exactly (numpy).
  3. Encode AAC exactly once.
  4. Mux with the video stream copied (no re-encode) from --video
     (default: the first input).

Usage:
    python pcm_join.py -o joined.mp4 seg1.mp4 seg2.mp4 seg3.mp4
    python pcm_join.py -o joined.mp4 --video full_video.mp4 seg1.mp4 seg2.mp4
Exit codes: 0 = success, 2 = error.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

TARGET_RATE = 48000
TARGET_CHANNELS = 2


def decode_to_wav(src: str, dst: Path) -> None:
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", src,
        "-vn", "-ac", str(TARGET_CHANNELS), "-ar", str(TARGET_RATE),
        "-c:a", "pcm_s16le", str(dst),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"decode failed for {src}: {proc.stderr.strip()}")


def read_wav_pcm(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        if wf.getframerate() != TARGET_RATE or wf.getnchannels() != TARGET_CHANNELS:
            raise RuntimeError(f"{path}: expected {TARGET_RATE} Hz stereo WAV")
        frames = wf.readframes(wf.getnframes())
    return np.frombuffer(frames, dtype=np.int16).copy()


def write_wav_pcm(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(TARGET_CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(TARGET_RATE)
        wf.writeframes(samples.astype(np.int16).tobytes())


def join(inputs: list[str], output: str, video_source: str | None = None) -> dict:
    if not inputs:
        raise RuntimeError("no input files")
    video_source = video_source or inputs[0]
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        chunks: list[np.ndarray] = []
        for i, src in enumerate(inputs):
            wav_path = tmpdir / f"seg{i:03d}.wav"
            decode_to_wav(src, wav_path)
            chunks.append(read_wav_pcm(wav_path))
        joined = np.concatenate(chunks) if chunks else np.array([], dtype=np.int16)
        joined_wav = tmpdir / "joined.wav"
        write_wav_pcm(joined_wav, joined)
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-i", video_source, "-i", str(joined_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            output,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"mux failed: {proc.stderr.strip()}")
    total_samples = int(len(joined) // TARGET_CHANNELS)
    return {
        "inputs": inputs,
        "video_source": video_source,
        "output": output,
        "sample_rate": TARGET_RATE,
        "channels": TARGET_CHANNELS,
        "total_samples_per_channel": total_samples,
        "duration_seconds": round(total_samples / TARGET_RATE, 3),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sample-exact PCM audio join (48 kHz stereo, one AAC encode).")
    parser.add_argument("inputs", nargs="+", help="input media files, in join order")
    parser.add_argument("-o", "--output", required=True, help="output mp4 file")
    parser.add_argument("--video", help="file to copy the video stream from (default: first input)")
    args = parser.parse_args(argv)
    try:
        info = join(args.inputs, args.output, args.video)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"pcm_join: wrote {info['output']} "
          f"({info['duration_seconds']}s, {info['total_samples_per_channel']} samples/channel @ {TARGET_RATE} Hz)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
