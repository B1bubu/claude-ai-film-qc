# AI Film QC for Claude Code

**Claude generates video. This skill makes Claude QC it like a real film crew.**

A Claude Code skill + Python toolkit that quality-checks AI-generated video
segments and joined films before delivery — measuring densely, and at the
right layer.

## The problem

AI video models (Seedance, MiniMax, Veo, Kling, Runway…) fail in specific,
measurable ways that a quick preview hides:

- **Frozen motion** — the subject stops moving for ~1 s mid-shot. A sparse
  0.5 s / 1 fps sampling grid dilutes a 0.92 s freeze into "there is motion".
- **Duplicated frames** — the model or a bad join repeats frames.
- **Lost audio after a join** — joining segments whose sample rates differ
  (32 kHz vs 96 kHz) with the concat demuxer silently deletes whole
  segments' audio. Decoded-audio checks can't see it: the decoder stitches
  across the hole.
- **Silent holes mid-shot** and audio that piles up at 100–200 Hz, sounding
  weak on phone speakers.
- **Invented dialogue** — stable speech-to-text words the script never asked
  for.
- **Cuts that ignore the script's rhythm.**

This toolkit was distilled from real production failures. Every time a
human eye or ear caught a defect that automated QC had passed, the QC suite
— not just the film — was patched. The 6 hard rules are documented in
[docs/qc-rules.md](docs/qc-rules.md).

## Features

| Check | What it measures | FAIL condition |
|---|---|---|
| `frame_scan.py` | Mean absolute diff of **every** frame (64×36 gray via ffmpeg pipe) | DIFF < 2.0 sustained ≥ 0.5 s, or ≥ 3 exact-duplicate frames |
| `audio_packet_check.py` | Audio **packet** timestamps (ffprobe) binned per 0.5 s | Any missing bin = lost audio |
| `audio_rms_check.py` | RMS per 0.5 s window + 400–800 Hz mid-band energy (FFT) | Any window RMS < 0.02 |
| `scene_cut_check.py` | Scene cuts via `ffmpeg gt(scene,0.3)`, optional compare vs script | Missing/extra cuts vs `--expected` |
| `pcm_join.py` | Sample-exact PCM join: decode → 48 kHz stereo WAV → concat → one AAC encode → video copy | — (the safe way to join) |
| `contact_sheet.py` | 1 fps tiled JPEG for the visual check | — (eyes first) |
| `qc_report.py` | All of the above → `report.json` + `report.md` | Any check FAILs |

All scripts: Python 3.10+, stdlib + numpy only, ffmpeg/ffprobe via
subprocess, argparse CLI, exit codes `0` PASS / `1` FAIL / `2` error.

## Quick start

```bash
git clone https://github.com/B1bubu/claude-ai-film-qc.git
cd claude-ai-film-qc
pip install -r requirements.txt   # numpy; ffmpeg/ffprobe must be on PATH

# Generate demo videos (good / frozen / silent-gap)
python examples/make_demo_videos.py examples/demo

# QC them
python scripts/qc_report.py examples/demo/good.mp4       --out-dir /tmp/qc-good
python scripts/qc_report.py examples/demo/frozen.mp4     --out-dir /tmp/qc-frozen
python scripts/qc_report.py examples/demo/silent_gap.mp4 --out-dir /tmp/qc-gap
```

Expected verdicts:

| Demo file | Verdict | Failing check |
|---|---|---|
| `good.mp4` | **PASS** | — |
| `frozen.mp4` | **FAIL** | `frame_scan` (frozen 2.0–3.0 s, DIFF < 2.0 for 1.0 s) |
| `silent_gap.mp4` | **FAIL** | `audio_packet_check` (missing bins after 2.0 s) |

Sample reports from these exact runs are committed under
[`examples/sample-reports/`](examples/sample-reports/).

## Install as a Claude Code skill

```bash
mkdir -p ~/.claude/skills/claude-ai-film-qc
cp SKILL.md ~/.claude/skills/claude-ai-film-qc/
cp -r scripts docs ~/.claude/skills/claude-ai-film-qc/
```

Then ask Claude to "QC this segment before delivery" — the skill runs the
full workflow: `qc_report.py` → read JSON → contact sheet by eye → STT
check for invented dialogue → scene cuts vs script. A FAIL segment gets its
prompt fixed and is regenerated. It is never delivered.

## Usage examples

```bash
# Full report for one segment
python scripts/qc_report.py segment.mp4 --out-dir qc/segment

# Individual measurements
python scripts/frame_scan.py segment.mp4 --json
python scripts/audio_packet_check.py joined.mp4 --json
python scripts/audio_rms_check.py segment.mp4 --json
python scripts/scene_cut_check.py film.mp4 --expected cuts.json
python scripts/contact_sheet.py segment.mp4 -o sheet.jpg

# Join segments the safe way (PCM layer), then re-check packets
python scripts/pcm_join.py -o joined.mp4 seg1.mp4 seg2.mp4 seg3.mp4
python scripts/audio_packet_check.py joined.mp4
```

`cuts.json` is a JSON list of intended cut times in seconds, e.g.
`[3.0, 6.5, 9.0]`.

## Sample report

```markdown
# AI Film QC Report — `examples/demo/frozen.mp4`

**Overall verdict: FAIL**

| Check | Verdict | Detail |
|---|---|---|
| frame_scan | FAIL | 144 frames @ 24.0 fps; frozen: 2.0-3.0s |
| audio_packet_check | PASS | 260 packets, 12 bins |
| audio_rms_check | PASS | mid-band ratio 0.9997 |
| scene_cut_check | PASS | 0 cuts at [] |

**Action: fix the failing check(s) — edit the prompt and regenerate the
segment. Never deliver a FAIL.**
```

(Full JSON + Markdown samples: [`examples/sample-reports/`](examples/sample-reports/).)

## Tests

```bash
pip install pytest numpy
python -m pytest tests/ -q
```

Unit tests cover the pure logic: frozen-run detection on synthetic diff
arrays, exact-duplicate runs, packet binning, RMS windows, mid-band ratio,
and expected-cut comparison. No network, no media files required.

## Roadmap

- Speech-to-text integration (Whisper) for the invented-dialogue check,
  with slice-stability scoring on suspicious clusters.
- Subject-size tracking across frames ≥ 1 s apart for the "growing smaller"
  walk-away rule.
- Per-take color-delta measurement to feed Rule 4 corrections.
- Loudnorm final-pass helper (original model audio stays 100% intact until
  that single final pass).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Bao Vo.

---

*Note for Vietnamese creators: the rules in `docs/qc-rules.md` were distilled
from Vietnamese AI-film production feedback. Issues and PRs in Vietnamese are
welcome.*
