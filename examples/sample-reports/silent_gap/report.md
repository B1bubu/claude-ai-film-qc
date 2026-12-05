# AI Film QC Report — `examples/demo/silent_gap.mp4`

**Overall verdict: FAIL**

- Duration: 6.000000 s
- Size: 575488 bytes
- Bit rate: 767317

| Check | Verdict | Detail |
|---|---|---|
| frame_scan | PASS | 144 frames @ 24.0 fps |
| audio_packet_check | FAIL | 88 packets, 12 bins; missing: 2.0-2.5s, 2.5-3.0s, 3.0-3.5s, 3.5-4.0s, 4.0-4.5s, 4.5-5.0s, 5.0-5.5s, 5.5-6.0s |
| audio_rms_check | PASS | mid-band ratio 0.9989 |
| scene_cut_check | PASS | 0 cuts at [] |

**Action: fix the failing check(s) — edit the prompt and regenerate the segment. Never deliver a FAIL.**
