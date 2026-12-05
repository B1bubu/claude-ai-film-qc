#!/usr/bin/env python3
"""Per-frame motion scan for AI-generated video.

Decodes every frame at small grayscale resolution through an ffmpeg pipe and
measures the mean absolute difference (DIFF, 0-255 scale) between consecutive
frames.

Hard rules (see docs/qc-rules.md):
  * DIFF < 2.0 sustained for >= 0.5 s inside an action shot  -> FAIL (frozen)
  * >= 3 consecutive exact-duplicate frames                 -> FAIL

A sparse sampling grid (one frame every 0.5 s / 1 fps) is never used here:
it dilutes a 0.92 s freeze into "there is motion". Every frame is measured.

Usage:
    python frame_scan.py video.mp4 [--json]
Exit codes: 0 = PASS, 1 = FAIL, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

import numpy as np

SCALE_W = 64
SCALE_H = 36
FRAME_BYTES = SCALE_W * SCALE_H
DIFF_THRESHOLD = 2.0
MIN_FROZEN_SECONDS = 0.5
MIN_DUPLICATE_FRAMES = 3


def probe_fps_duration(path: str) -> tuple[float, float]:
    """Return (fps, duration_seconds) for the first video stream."""
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=avg_frame_rate,r_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    data = json.loads(out.stdout)
    streams = data.get("streams") or []
    if not streams:
        raise RuntimeError("no video stream found")
    rate = streams[0].get("avg_frame_rate") or streams[0].get("r_frame_rate") or "0/1"
    num, _, den = rate.partition("/")
    fps = float(num) / float(den) if float(den or 0) else 0.0
    if fps <= 0:
        fps = 24.0
    duration = float((data.get("format") or {}).get("duration") or 0.0)
    return fps, duration


def decode_gray_frames(path: str) -> list[bytes]:
    """Decode all frames as 64x36 grayscale raw bytes via ffmpeg pipe."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", path,
        "-vf", f"scale={SCALE_W}:{SCALE_H},format=gray",
        "-f", "rawvideo", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {proc.stderr.decode(errors='replace').strip()}")
    raw = proc.stdout
    n = len(raw) // FRAME_BYTES
    return [raw[i * FRAME_BYTES:(i + 1) * FRAME_BYTES] for i in range(n)]


def frame_diffs(frames: list[bytes]) -> list[float]:
    """Mean absolute difference between consecutive frames (0-255 scale)."""
    diffs: list[float] = []
    prev = None
    for frame in frames:
        arr = np.frombuffer(frame, dtype=np.uint8).astype(np.int16)
        if prev is not None:
            diffs.append(float(np.mean(np.abs(arr - prev))))
        prev = arr
    return diffs


def find_frozen_runs(
    diffs: list[float],
    fps: float,
    threshold: float = DIFF_THRESHOLD,
    min_seconds: float = MIN_FROZEN_SECONDS,
) -> list[dict]:
    """Find runs where DIFF < threshold sustained for >= min_seconds.

    diffs[i] is the difference between frame i and frame i+1, so a run of
    k low diffs covers k+1 frames and lasts k/fps seconds.
    """
    runs: list[dict] = []
    if fps <= 0:
        return runs
    min_diffs = max(1, int(round(min_seconds * fps)))
    start = None
    for i, d in enumerate(diffs):
        if d < threshold:
            if start is None:
                start = i
        else:
            if start is not None and (i - start) >= min_diffs:
                runs.append(_run(start, i - 1, fps))
            start = None
    if start is not None and (len(diffs) - start) >= min_diffs:
        runs.append(_run(start, len(diffs) - 1, fps))
    return runs


def _run(first_diff: int, last_diff: int, fps: float) -> dict:
    return {
        "start_frame": first_diff,
        "end_frame": last_diff + 1,
        "start_time": round(first_diff / fps, 3),
        "end_time": round((last_diff + 1) / fps, 3),
        "duration": round((last_diff - first_diff + 1) / fps, 3),
    }


def find_duplicate_runs(equal_flags: list[bool], min_frames: int = MIN_DUPLICATE_FRAMES) -> list[dict]:
    """Find runs of >= min_frames consecutive exact-duplicate frames.

    equal_flags[i] is True when frame i+1 is byte-identical to frame i, so a
    run of k True flags means k+1 identical frames.
    """
    runs: list[dict] = []
    min_flags = min_frames - 1
    start = None
    for i, eq in enumerate(equal_flags):
        if eq:
            if start is None:
                start = i
        else:
            if start is not None and (i - start) >= min_flags:
                runs.append({"start_frame": start, "end_frame": i, "frames": i - start + 1})
            start = None
    if start is not None and (len(equal_flags) - start) >= min_flags:
        runs.append({"start_frame": start, "end_frame": len(equal_flags), "frames": len(equal_flags) - start + 1})
    return runs


def scan(path: str) -> dict:
    fps, duration = probe_fps_duration(path)
    frames = decode_gray_frames(path)
    if len(frames) < 2:
        raise RuntimeError("video has fewer than 2 frames")
    diffs = frame_diffs(frames)
    equal_flags = [frames[i + 1] == frames[i] for i in range(len(frames) - 1)]
    frozen = find_frozen_runs(diffs, fps)
    duplicates = find_duplicate_runs(equal_flags)
    verdict = "FAIL" if (frozen or duplicates) else "PASS"
    return {
        "check": "frame_scan",
        "file": path,
        "fps": round(fps, 3),
        "duration": round(duration, 3),
        "frames": len(frames),
        "diff_threshold": DIFF_THRESHOLD,
        "min_frozen_seconds": MIN_FROZEN_SECONDS,
        "frozen_runs": frozen,
        "duplicate_runs": duplicates,
        "verdict": verdict,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-frame motion scan (frozen / duplicate frames).")
    parser.add_argument("video", help="input video file")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    args = parser.parse_args(argv)
    try:
        result = scan(args.video)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"frame_scan: {result['verdict']}  ({result['frames']} frames @ {result['fps']} fps)")
        for run in result["frozen_runs"]:
            print(f"  FROZEN {run['start_time']}s-{run['end_time']}s ({run['duration']}s, DIFF<{DIFF_THRESHOLD})")
        for run in result["duplicate_runs"]:
            print(f"  DUPLICATE frames {run['start_frame']}-{run['end_frame']} ({run['frames']} identical frames)")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
