#!/usr/bin/env python3
"""Build a contact-sheet JPEG (one frame per second, tiled) for visual QC.

The contact sheet is check #1 of the QC suite: a human (or Claude) looks at
it before trusting any number. Metrics never replace eyes.

Usage:
    python contact_sheet.py video.mp4 [-o sheet.jpg] [--cols 6] [--width 320]
Exit codes: 0 = success, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys


def probe_duration(path: str) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    data = json.loads(out.stdout)
    return float((data.get("format") or {}).get("duration") or 0.0)


def build(path: str, output: str, cols: int = 6, width: int = 320, fps: int = 1) -> dict:
    duration = probe_duration(path)
    frames = max(1, int(math.ceil(duration * fps)))
    rows = max(1, int(math.ceil(frames / cols)))
    vf = f"fps={fps},scale={width}:-1,tile={cols}x{rows}:margin=4:padding=4"
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", path,
        "-vf", vf, "-frames:v", "1", "-q:v", "3", output,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg contact sheet failed: {proc.stderr.strip()}")
    return {"input": path, "output": output, "duration": round(duration, 3),
            "frames": frames, "grid": f"{cols}x{rows}"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Contact sheet JPEG for visual QC.")
    parser.add_argument("video", help="input video file")
    parser.add_argument("-o", "--output", default="contact_sheet.jpg", help="output jpg (default contact_sheet.jpg)")
    parser.add_argument("--cols", type=int, default=6, help="grid columns (default 6)")
    parser.add_argument("--width", type=int, default=320, help="tile width in px (default 320)")
    args = parser.parse_args(argv)
    try:
        info = build(args.video, args.output, args.cols, args.width)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"contact_sheet: wrote {info['output']} ({info['frames']} frames, grid {info['grid']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
