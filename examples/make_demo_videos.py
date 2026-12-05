#!/usr/bin/env python3
"""Generate three demo videos with ffmpeg lavfi for trying the QC suite.

  good.mp4        6 s moving test pattern + continuous 440 Hz tone
                  -> expected QC: PASS
  frozen.mp4      moving pattern, but seconds 2-3 are one frozen frame
                  -> expected QC: FAIL (frame_scan: frozen + duplicates)
  silent_gap.mp4  moving pattern; audio is a tone for 0-2 s, then no audio
                  packets at all for the rest of the file
                  -> expected QC: FAIL (audio_packet_check: missing bins)

Usage:
    python examples/make_demo_videos.py [output_dir]   (default: examples/demo)
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SIZE = "640x360"
RATE = 24


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{proc.stderr.strip()[-800:]}")


def make_good(out: Path) -> None:
    run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size={SIZE}:rate={RATE}:duration=6",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
        "-filter:a", "volume=0.5",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        str(out),
    ])


def make_frozen(out: Path, work: Path) -> None:
    seg1 = work / "frozen_seg1.mp4"
    seg2 = work / "frozen_seg2.mp4"
    seg3 = work / "frozen_seg3.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"testsrc2=size={SIZE}:rate={RATE}:duration=2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(seg1)])
    # One single frame looped for 1 second: exact-duplicate frames.
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"testsrc2=size={SIZE}:rate={RATE}:duration=1",
         "-vf", f"select='eq(n\\,0)',loop=loop={RATE - 1}:size=1:start=0,setpts=N/({RATE}*TB)",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(seg2)])
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"testsrc2=size={SIZE}:rate={RATE}:duration=3",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(seg3)])
    listfile = work / "frozen_list.txt"
    listfile.write_text("".join(f"file '{p.resolve()}'\n" for p in (seg1, seg2, seg3)), encoding="utf-8")
    run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(listfile),
        "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
        "-filter:a", "volume=0.5",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
        str(out),
    ])


def make_silent_gap(out: Path) -> None:
    # Audio packets exist only for the first 2 s; bins after 2.0 s are missing.
    run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size={SIZE}:rate={RATE}:duration=6",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-filter:a", "volume=0.5",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        str(out),
    ])


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("examples/demo")
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "_segments"
    work.mkdir(exist_ok=True)
    make_good(out_dir / "good.mp4")
    make_frozen(out_dir / "frozen.mp4", work)
    make_silent_gap(out_dir / "silent_gap.mp4")
    print(f"wrote {out_dir}/good.mp4, {out_dir}/frozen.mp4, {out_dir}/silent_gap.mp4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
