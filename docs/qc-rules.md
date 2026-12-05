# The 6 Hard Rules of AI Film QC

These rules were distilled from real production failures on AI-generated
short films. Every time a human eye or ear caught a defect that automated
QC had passed, the QC suite — not just the film — was patched. The core
principle: **measure densely, and measure at the right layer.** Sparse
grids and decoded-media measurements hide exactly the defects AI video
models produce most.

The human eye/ear is always the final verdict. A QC PASS means "no known
defect class was detected", never "done".

---

## Rule 1 — Scan every frame (picture)

Run a per-frame scan on every segment and on the final joined film.

- Mean absolute frame difference (DIFF) < 2.0 sustained for >= 0.5 s inside
  an action shot = **FAIL** (frozen motion).
- >= 3 consecutive exact-duplicate frames = **FAIL**.

**Why:** a sparse grid (one sample every 0.5 s, or 1 fps) dilutes a 0.92 s
freeze into "there is motion". Only a frame-by-frame diff sees it. Never
conclude "moving" from a sparse grid.

Tool: `scripts/frame_scan.py`

## Rule 2 — Check audio at the packet layer (sound)

After **every** join/mux, run
`ffprobe -show_entries packet=pts_time` on the audio stream and bin the
packet timestamps into 0.5 s bins. A missing bin = **lost audio = FAIL**.

**Why:** RMS and decode-based checks cannot see a packet gap. The decoder
silently stitches content across the hole and shifts timing, so decoded
audio sounds continuous while a chunk of the soundtrack is simply not in
the file. Only container packets tell the truth.

Tool: `scripts/audio_packet_check.py`

## Rule 3 — Join audio at the PCM layer

Never join audio with the concat demuxer + re-encode when the input sample
rates differ. A 32 kHz segment joined with 96 kHz segments that way loses
its audio entirely.

Instead: decode each file to WAV 48 kHz stereo, concatenate the PCM
samples exactly (numpy), encode AAC exactly once, and mux with the video
stream copied.

Tool: `scripts/pcm_join.py`

## Rule 4 — Measure color delta per take before correcting

Never apply a saved color formula blind. Measure each take's delta first —
a take that is already warm gets pushed the wrong way by a formula that
adds red. Filter boundaries must be the take's real internal cuts, measured
with scene detection. Apply color with an `enable()` filter on the joined
film, or split/trim/concat inside a **single** encode — splitting to files
and concatenating duplicates frames at the joins.

Tools: `scripts/scene_cut_check.py` for real cut boundaries.

## Rule 5 — Motion must read as motion

- A "walking away" shot requires a **static camera** and the subject
  **growing smaller**. A tracking shot that keeps the subject the same size
  reads to the eye as walking in place. Verify by comparing subject size
  across frames at least 1 s apart.
- A walking / dolly shot with stepping judder: smooth only that shot with
  `fps=12 -> minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1`,
  then verify by eye at 8 fps and at full resolution that nothing breaks.
  Measure packet intervals first to rule out a timestamp defect before
  blaming the motion.

Tool: `scripts/frame_scan.py` for the underlying per-frame evidence.

## Rule 6 — Measure sound per 0.5 s, and demand mid-band energy

- RMS per 0.5 s window on the raw take. A window < 0.02 in the middle of an
  action shot is an audio hole — regenerate the take.
- Generated audio often piles energy at 100–200 Hz, which sounds weak on
  phone speakers. A good take needs clear mid-band (400–800 Hz) energy.

Tool: `scripts/audio_rms_check.py`

---

## The full pre-delivery checklist

1. **Contact sheet, looked at by eye** (`scripts/contact_sheet.py`).
2. **Speech-to-text over the whole segment** — stable transcribed words the
   script never asked for mean the model invented dialogue = FAIL.
3. **Slice-stability** on any suspicious STT cluster.
4. **Scene cuts** (`ffmpeg gt(scene,0.3)`) compared against the script's
   rhythm — mismatch = FAIL (`scripts/scene_cut_check.py`).
5. **ffprobe + STT on the final joined film** — and the packet check
   (Rule 2) after every join.

A FAIL segment is regenerated with a fixed prompt. It is never delivered.
Original model audio is kept 100% intact during joins; only a final
loudnorm pass is applied.
