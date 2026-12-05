---
name: claude-ai-film-qc
description: QC AI-generated video segments and joined films before delivery — per-frame frozen/duplicate scan, audio packet-gap check, RMS + mid-band audio check, scene-cut vs script comparison, contact sheet, and sample-exact PCM audio joins. Use whenever generating, joining, or delivering AI video (Seedance, MiniMax, Veo, Kling, Runway, etc.) or when asked to verify/QC a video file.
---

# AI Film QC for Claude Code

Claude generates video. This skill makes Claude QC it like a real film crew.

AI video models fail in specific, measurable ways: frozen motion, duplicated
frames, lost audio packets after a join, silent holes mid-shot, invented
dialogue, cuts that ignore the script. This skill measures all of them —
densely, and at the right layer (packets for audio, every frame for motion).

The human eye/ear is the final verdict. A QC PASS means "no known defect
class was detected", never "done".

## Setup

Requires Python 3.10+, numpy, and ffmpeg/ffprobe on PATH.

```bash
pip install -r requirements.txt
```

## Workflow

### 1. QC every generated segment, then the final joined film

```bash
python scripts/qc_report.py segment.mp4 --out-dir qc/segment
```

This runs probe + frame scan + audio packet check + audio RMS check +
scene-cut detection and writes `report.json` + `report.md`. Read the JSON.

- **Overall PASS** → proceed to the visual and STT checks below.
- **Overall FAIL** → the segment is not deliverable. Fix the prompt (or the
  join, if `audio_packet_check` failed after a join) and **regenerate the
  segment**. Re-run QC on the new take. Never deliver a FAIL, and never
  "fix it in post" by hiding the defect.

### 2. Visual check — contact sheet

```bash
python scripts/contact_sheet.py segment.mp4 -o qc/segment/contact_sheet.jpg
```

Look at the contact sheet. Character drift, broken hands, fake text,
wrong wardrobe — numbers cannot see these. Eyes first, metrics second.

### 3. Speech-to-text check

Transcribe the whole segment (e.g. Whisper). **Stable transcribed words the
script never asked for = the model invented dialogue = FAIL.** Regenerate.
Check any suspicious STT cluster for slice-stability before trusting it.

### 4. Scene cuts vs script

```bash
python scripts/scene_cut_check.py film.mp4 --expected cuts.json
```

`cuts.json` is a JSON list of intended cut times in seconds. Missing or
extra cuts against the script's rhythm = FAIL.

### 5. Joining segments — PCM layer only

Never join audio with the concat demuxer + re-encode across different
sample rates (32 kHz segments lose their audio entirely). Use:

```bash
python scripts/pcm_join.py -o joined.mp4 seg1.mp4 seg2.mp4 seg3.mp4
```

This decodes each input to 48 kHz stereo WAV, concatenates PCM
sample-exactly, encodes AAC once, and copies the video stream. After
**every** join, re-run the packet check on the result:

```bash
python scripts/audio_packet_check.py joined.mp4
```

### 6. Individual checks (when you need one measurement)

```bash
python scripts/frame_scan.py video.mp4 --json        # frozen / duplicate frames
python scripts/audio_packet_check.py video.mp4 --json # lost-audio packet bins
python scripts/audio_rms_check.py video.mp4 --json    # 0.5 s RMS + mid-band energy
python scripts/scene_cut_check.py video.mp4 --json    # cut list
```

Exit codes everywhere: `0` = PASS, `1` = FAIL, `2` = error.

## Hard rules (summary — full rationale in docs/qc-rules.md)

1. Scan **every frame**. DIFF < 2.0 for >= 0.5 s in an action shot = FAIL;
   >= 3 exact-duplicate frames = FAIL. A 0.5 s / 1 fps grid hides freezes.
2. After every join, check **audio packets** in 0.5 s bins. Missing bin =
   lost audio. Decoded-audio checks cannot see packet gaps.
3. Join audio at the **PCM layer** (48 kHz stereo WAV, sample-exact, one
   AAC encode, video copy).
4. Measure **color delta per take** before correcting; filter boundaries =
   real internal cuts from scene detection.
5. Walk-away shots: **static camera + subject growing smaller**. Tracking
   at constant size reads as walking in place.
6. RMS per 0.5 s; window < 0.02 mid-action = audio hole. Good takes need
   clear **400–800 Hz mid-band** energy (phone speakers).

## Reporting

When reporting QC results to the user, always name the failing check, the
time range, and the measured value — e.g. "frame_scan FAIL: frozen
2.0–3.0 s (DIFF < 2.0 for 1.0 s)". Never report a bare PASS/FAIL without
evidence, and never call a film "done" on a QC PASS alone: the contact
sheet and STT checks are part of delivery.
