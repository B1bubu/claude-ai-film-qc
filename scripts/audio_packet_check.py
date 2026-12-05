#!/usr/bin/env python3
"""Audio packet-gap check at the container layer.

After EVERY join/mux, inspect audio packet timestamps with ffprobe and bin
them into 0.5 s bins. A missing bin means lost audio.

Why not measure decoded audio (RMS / decode)? A decoder silently stitches
content across a packet gap and shifts timing, so decoded measurements
cannot see the hole. Only the packet layer shows it.

Usage:
    python audio_packet_check.py video.mp4 [--json] [--bin 0.5]
Exit codes: 0 = PASS, 1 = FAIL, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys

DEFAULT_BIN = 0.5


def probe_duration(path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    data = json.loads(out.stdout)
    return float((data.get("format") or {}).get("duration") or 0.0)


def packet_pts_times(path: str) -> list[float]:
    """Return pts_time of every audio packet (first audio stream)."""
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "packet=pts_time", "-of", "csv=p=0", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    times: list[float] = []
    for line in out.stdout.splitlines():
        line = line.strip().rstrip(",")
        if not line:
            continue
        try:
            times.append(float(line))
        except ValueError:
            continue
    return sorted(times)


def bin_packets(pts_times: list[float], duration: float, bin_size: float = DEFAULT_BIN) -> dict:
    """Bin packet timestamps into fixed bins; report missing bins.

    Bin k covers [k*bin_size, (k+1)*bin_size). A trailing partial bin shorter
    than 0.1 s is ignored so container padding does not create false alarms.
    """
    if duration <= 0 or bin_size <= 0:
        return {"bins": [], "missing_bins": [], "num_bins": 0}
    num_bins = int(math.ceil(duration / bin_size))
    if num_bins > 0 and (duration - (num_bins - 1) * bin_size) < 0.1:
        num_bins -= 1
    bins = [False] * num_bins
    for t in pts_times:
        idx = int(t // bin_size)
        if 0 <= idx < num_bins:
            bins[idx] = True
    missing = [i for i, present in enumerate(bins) if not present]
    return {"bins": bins, "missing_bins": missing, "num_bins": num_bins}


def check(path: str, bin_size: float = DEFAULT_BIN) -> dict:
    duration = probe_duration(path)
    pts = packet_pts_times(path)
    result = bin_packets(pts, duration, bin_size)
    missing_ranges = [
        {"bin": i, "start_time": round(i * bin_size, 3), "end_time": round((i + 1) * bin_size, 3)}
        for i in result["missing_bins"]
    ]
    verdict = "FAIL" if (result["missing_bins"] or not pts) else "PASS"
    return {
        "check": "audio_packet_check",
        "file": path,
        "duration": round(duration, 3),
        "bin_size": bin_size,
        "packets": len(pts),
        "num_bins": result["num_bins"],
        "missing_bins": missing_ranges,
        "verdict": verdict,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audio packet-gap check (ffprobe packet bins).")
    parser.add_argument("video", help="input video file")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    parser.add_argument("--bin", type=float, default=DEFAULT_BIN, help="bin size in seconds (default 0.5)")
    args = parser.parse_args(argv)
    try:
        result = check(args.video, args.bin)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"audio_packet_check: {result['verdict']}  ({result['packets']} packets, {result['num_bins']} bins)")
        for miss in result["missing_bins"]:
            print(f"  MISSING bin {miss['bin']}: {miss['start_time']}s-{miss['end_time']}s (lost audio)")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
