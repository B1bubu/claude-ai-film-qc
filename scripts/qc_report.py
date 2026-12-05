#!/usr/bin/env python3
"""Full AI-film QC report: probe + frame scan + audio packets + audio RMS
+ scene cuts, in one run.

Writes report.json and report.md into --out-dir (default: qc-report/).
Overall verdict is FAIL if any check FAILs. A FAIL segment must be fixed
(prompt edited, segment regenerated) — never delivered.

Usage:
    python qc_report.py video.mp4 [--out-dir reports] [--expected cuts.json]
Exit codes: 0 = overall PASS, 1 = overall FAIL, 2 = error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import audio_packet_check
import audio_rms_check
import frame_scan
import scene_cut_check


def probe(path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-show_entries", "format=duration,size,bit_rate",
        "-of", "json", path,
    ]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()}")
    return json.loads(out.stdout)


def run_checks(path: str, expected: list[float] | None = None) -> dict:
    checks: dict[str, dict] = {}
    errors: dict[str, str] = {}

    def run(name, fn):
        try:
            checks[name] = fn()
        except Exception as exc:  # noqa: BLE001 - one bad check must not kill the report
            errors[name] = str(exc)
            checks[name] = {"check": name, "verdict": "ERROR", "error": str(exc)}

    run("frame_scan", lambda: frame_scan.scan(path))
    run("audio_packet_check", lambda: audio_packet_check.check(path))
    run("audio_rms_check", lambda: audio_rms_check.check(path))
    run("scene_cut_check", lambda: scene_cut_check.check(path, expected))

    verdicts = [c.get("verdict", "ERROR") for c in checks.values()]
    overall = "PASS" if all(v == "PASS" for v in verdicts) else "FAIL"
    return {
        "file": path,
        "probe": probe(path),
        "checks": checks,
        "overall_verdict": overall,
    }


def render_markdown(report: dict) -> str:
    lines: list[str] = []
    lines.append(f"# AI Film QC Report — `{report['file']}`")
    lines.append("")
    lines.append(f"**Overall verdict: {report['overall_verdict']}**")
    lines.append("")
    fmt = (report.get("probe") or {}).get("format") or {}
    if fmt:
        lines.append(f"- Duration: {fmt.get('duration', '?')} s")
        lines.append(f"- Size: {fmt.get('size', '?')} bytes")
        lines.append(f"- Bit rate: {fmt.get('bit_rate', '?')}")
        lines.append("")
    lines.append("| Check | Verdict | Detail |")
    lines.append("|---|---|---|")
    checks = report["checks"]

    fs = checks.get("frame_scan", {})
    detail = f"{fs.get('frames', '?')} frames @ {fs.get('fps', '?')} fps"
    if fs.get("frozen_runs"):
        detail += "; frozen: " + ", ".join(f"{r['start_time']}-{r['end_time']}s" for r in fs["frozen_runs"])
    if fs.get("duplicate_runs"):
        detail += f"; {len(fs['duplicate_runs'])} duplicate run(s)"
    lines.append(f"| frame_scan | {fs.get('verdict', '?')} | {detail} |")

    ap = checks.get("audio_packet_check", {})
    detail = f"{ap.get('packets', '?')} packets, {ap.get('num_bins', '?')} bins"
    if ap.get("missing_bins"):
        detail += "; missing: " + ", ".join(f"{m['start_time']}-{m['end_time']}s" for m in ap["missing_bins"])
    lines.append(f"| audio_packet_check | {ap.get('verdict', '?')} | {detail} |")

    ar = checks.get("audio_rms_check", {})
    detail = f"mid-band ratio {ar.get('overall_midband_ratio', '?')}"
    if ar.get("flagged_windows"):
        detail += "; low RMS: " + ", ".join(f"{w['start_time']}-{w['end_time']}s" for w in ar["flagged_windows"])
    lines.append(f"| audio_rms_check | {ar.get('verdict', '?')} | {detail} |")

    sc = checks.get("scene_cut_check", {})
    detail = f"{sc.get('cut_count', '?')} cuts at {sc.get('cuts', [])}"
    lines.append(f"| scene_cut_check | {sc.get('verdict', '?')} | {detail} |")

    lines.append("")
    if report["overall_verdict"] == "FAIL":
        lines.append("**Action: fix the failing check(s) — edit the prompt and regenerate the "
                     "segment. Never deliver a FAIL.**")
    else:
        lines.append("All automated checks passed. Still do the visual contact-sheet check and "
                     "the speech-to-text check (stable transcribed words the script never "
                     "asked for = the model invented dialogue = FAIL) before delivery.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Full AI-film QC report (JSON + Markdown).")
    parser.add_argument("video", help="input video file")
    parser.add_argument("--out-dir", default="qc-report", help="output directory (default qc-report/)")
    parser.add_argument("--expected", help="JSON file with expected cut times in seconds")
    args = parser.parse_args(argv)
    try:
        expected = scene_cut_check.load_expected(args.expected) if args.expected else None
        report = run_checks(args.video, expected)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out_dir / "report.md").write_text(render_markdown(report), encoding="utf-8")
    print(f"qc_report: {report['overall_verdict']}  (wrote {out_dir}/report.json and {out_dir}/report.md)")
    for name, check in report["checks"].items():
        print(f"  {name}: {check.get('verdict', '?')}")
    return 0 if report["overall_verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
