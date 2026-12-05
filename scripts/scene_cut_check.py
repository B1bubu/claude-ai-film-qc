#!/usr/bin/env python3
"""Scene-cut detection with ffmpeg (gt(scene,0.3)).

Lists detected cut times. With --expected cuts.json, compares detected cuts
against the script/shot list: a mismatch against the intended rhythm is a
FAIL. Expected file format: a JSON list of cut times in seconds, e.g.
[3.0, 6.5, 9.0], or an object {"cuts": [...]}.

Usage:
    python scene_cut_check.py video.mp4 [--json] [--expected cuts.json] [--tolerance 0.5]
Exit codes: 0 = PASS, 1 = FAIL, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

SCENE_THRESHOLD = 0.3
DEFAULT_TOLERANCE = 0.5
_PTS_RE = re.compile(r"pts_time:([0-9]+\.[0-9]+)")


def detect_cuts(path: str, threshold: float = SCENE_THRESHOLD) -> list[float]:
    cmd = [
        "ffmpeg", "-v", "info", "-i", path,
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg scene detection failed: {proc.stderr.strip()[-500:]}")
    cuts = [float(m) for m in _PTS_RE.findall(proc.stderr)]
    return sorted(cuts)


def compare_expected(detected: list[float], expected: list[float], tolerance: float = DEFAULT_TOLERANCE) -> dict:
    """Match each expected cut to the nearest detected cut within tolerance."""
    matched: list[dict] = []
    missing: list[float] = []
    used: set[int] = set()
    for exp in expected:
        best_idx = None
        best_delta = None
        for i, det in enumerate(detected):
            if i in used:
                continue
            delta = abs(det - exp)
            if delta <= tolerance and (best_delta is None or delta < best_delta):
                best_idx, best_delta = i, delta
        if best_idx is None:
            missing.append(exp)
        else:
            used.add(best_idx)
            matched.append({"expected": exp, "detected": detected[best_idx], "delta": round(best_delta, 3)})
    extra = [det for i, det in enumerate(detected) if i not in used]
    return {"matched": matched, "missing": missing, "extra": extra}


def load_expected(path: str) -> list[float]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("cuts", [])
    return [float(x) for x in data]


def check(path: str, expected: list[float] | None = None, tolerance: float = DEFAULT_TOLERANCE) -> dict:
    cuts = detect_cuts(path)
    result: dict = {
        "check": "scene_cut_check",
        "file": path,
        "scene_threshold": SCENE_THRESHOLD,
        "cuts": [round(c, 3) for c in cuts],
        "cut_count": len(cuts),
    }
    if expected is None:
        result["verdict"] = "PASS"
        result["note"] = "no expected cut list given; detection only"
    else:
        comparison = compare_expected(cuts, expected, tolerance)
        result["expected"] = expected
        result["tolerance"] = tolerance
        result["comparison"] = comparison
        result["verdict"] = "FAIL" if (comparison["missing"] or comparison["extra"]) else "PASS"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scene-cut detection (ffmpeg gt(scene,0.3)).")
    parser.add_argument("video", help="input video file")
    parser.add_argument("--json", action="store_true", help="print JSON report")
    parser.add_argument("--expected", help="JSON file with expected cut times in seconds")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                        help="match tolerance in seconds (default 0.5)")
    args = parser.parse_args(argv)
    try:
        expected = load_expected(args.expected) if args.expected else None
        result = check(args.video, expected, args.tolerance)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"scene_cut_check: {result['verdict']}  ({result['cut_count']} cuts: {result['cuts']})")
        comp = result.get("comparison")
        if comp:
            for exp in comp["missing"]:
                print(f"  MISSING expected cut at {exp}s")
            for det in comp["extra"]:
                print(f"  EXTRA detected cut at {det}s")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
