# AI Film QC Report — `examples/demo/frozen.mp4`

**Overall verdict: FAIL**

- Duration: 6.000000 s
- Size: 508320 bytes
- Bit rate: 677760

| Check | Verdict | Detail |
|---|---|---|
| frame_scan | FAIL | 144 frames @ 24.0 fps; frozen: 2.0-3.0s |
| audio_packet_check | PASS | 260 packets, 12 bins |
| audio_rms_check | PASS | mid-band ratio 0.9997 |
| scene_cut_check | PASS | 0 cuts at [] |

**Action: fix the failing check(s) — edit the prompt and regenerate the segment. Never deliver a FAIL.**
