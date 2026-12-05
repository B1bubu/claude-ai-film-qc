# Contributing

Thanks for helping make AI-film QC stricter. The golden rule of this
project: **every defect a human eye or ear catches that QC passed is a hole
in the QC suite — patch the suite, not just the film.**

## Ground rules

- New checks must measure densely and at the right layer (every frame for
  motion, packets for audio integrity). Sparse sampling grids and
  decoded-media shortcuts need a written justification.
- Every check ships with unit tests for its pure logic that run without
  network and without media files.
- No fake metrics anywhere: no invented stars, downloads, or benchmark
  numbers in docs or code.
- Scripts stay stdlib + numpy, calling ffmpeg/ffprobe via subprocess.
  argparse CLI, exit codes 0 = PASS / 1 = FAIL / 2 = error.

## Running tests

```bash
pip install pytest numpy
python -m pytest tests/ -q
```

## Trying the demo

```bash
python examples/make_demo_videos.py examples/demo
python scripts/qc_report.py examples/demo/good.mp4 --out-dir /tmp/qc-good
python scripts/qc_report.py examples/demo/frozen.mp4 --out-dir /tmp/qc-frozen
python scripts/qc_report.py examples/demo/silent_gap.mp4 --out-dir /tmp/qc-gap
```

Expected: `good.mp4` PASS, `frozen.mp4` FAIL (frame_scan),
`silent_gap.mp4` FAIL (audio_packet_check).

## Pull requests

Keep PRs focused: one check or one fix per PR, with the failing input that
motivated it described in the PR body (a synthetic lavfi repro is ideal).
