# ADR-0048 — VAAPI QP 16 stays the default encoder; the doubled frames came from the recording

Data: 2026-12-09 | Status: przyjete (agent, zadanie A-H z 2026-12-08, punkt E) | Drzwi: dwukierunkowe | Przeglad: 2027-01-09

**Kontekst:** 2026-12-08 07:08 UTC the long's full 2K on h264_vaapi QP 16 failed smooth_check with 131 doubled frames; the
next runs went to libx264 and still failed (35, then 65). The memory note said "VAAPI QP 16 gave 131 doubled frames".

**Pomiar (2026-12-09, 120 s from 15:00 of the 2026-12-04 recording, 2560x1440, smooth_check):**

| source | encoder | doubled | pulse | size |
|---|---|---|---|---|
| original recording | h264_vaapi CQP 16 | 175 | 1.23x | 273 MB |
| original recording | libx264 medium crf 18 | 94 | 1.17x | 226 MB |
| repaired (ingest_check / rec_flow2) | h264_vaapi CQP 16 | 0 | 1.40x | 282 MB |
| repaired | libx264 medium crf 18 | 0 | 1.05x | 208 MB |

The phone doubled the frames. VAAPI turns the phone's near copies into exact copies (its skip blocks), so it shows more
of them than libx264, which keeps a little noise between two near copies; neither makes doubled frames out of a clean
recording. The 131 were the recording, seen more sharply.

**Kryteria:** (1) smooth_check passes; (2) speed (VAAPI 12 % faster with 3 shorts at once, docs/gpu-2026-11-28.md);
(3) no new setting to maintain.

**Decyzja:** keep `video_enc.VAAPI_QP = 16` and VP_ENCODER=auto. The fix is upstream: `ingest_check.py gate` (commit 91865b4,
docs/RUNBOOK.md) refuses a recording with >= 20 doubled frames in motion before any edit, and `assemble.py` checks the rough cut
while stage 2 draws. libx264 stays the fallback (`VP_ENCODER=x264`, and assemble.py re-makes the picture on libx264 when
the GPU encode fails). No other VAAPI setting was needed: on a clean recording QP 16 measured 0 doubled, pulse 1.40x < 1.8.

**Koszt cykliczny:** none. If smooth_check ever fails on a VAAPI film whose recording passed ingest_check, measure the same
chunk on both encoders as above before changing a setting.
