# AI Film QC Report — `examples/demo/good.mp4`

**Overall verdict: PASS**

- Duration: 6.000000 s
- Size: 612032 bytes
- Bit rate: 816042

| Check | Verdict | Detail |
|---|---|---|
| frame_scan | PASS | 144 frames @ 24.0 fps |
| audio_packet_check | PASS | 260 packets, 12 bins |
| audio_rms_check | PASS | mid-band ratio 0.9997 |
| scene_cut_check | PASS | 0 cuts at [] |

All automated checks passed. Still do the visual contact-sheet check and the speech-to-text check (stable transcribed words the script never asked for = the model invented dialogue = FAIL) before delivery.
