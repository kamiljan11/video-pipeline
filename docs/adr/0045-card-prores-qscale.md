# ADR-0045 — Full cards as ProRes 4444 at qscale 4

Data: 2026-12-09 | Status: przyjete (agent, zadanie A-H z 2026-12-08, punkt D) | Drzwi: dwukierunkowe | Przeglad: 2027-01-09

**Kontekst:** the full 2K cards of one 35-min long took 60 GB (`~/.cache/vp-long-2026-12-06/gfx`, 251 .mov; the plan
note said 95 GB with behind copies). Each is ProRes 4444 at prores_ks's default quantiser; stage 2 decodes them all.

**Pomiar (2026-12-09, ch2_czat, 362 frames 2560x1440, the busiest card; composite over testsrc2, final x264 medium crf 18,
PSNR against the composite of the original card):**

| variant | size | decode (2 threads) | final PSNR |
|---|---|---|---|
| ProRes 4444 default (today) | 625 MB | 13.97 s | 50.94 dB |
| ProRes 4444 alpha_bits 8 | 606 MB | 13.89 s | — (composite 60.98 dB) |
| ProRes 4444 qscale 3 | 322 MB | 9.06 s | 50.72 dB |
| **ProRes 4444 qscale 4** | **276 MB** | **8.54 s** | **50.63 dB** |
| ProRes 4444 qscale 6 | 218 MB | 8.02 s | 50.30 dB (composite 54.74 dB, SSIM 0.9974) |
| FFV1 lossless (alpha) | 701 MB (ch3_sto 125 vs 218) | 60.28 s | identical frames |

ch3_sto (a lighter card): 218 -> 156 MB at qscale 4. FFV1 is lossless but decodes 4x slower and is bigger on busy cards.

**Decyzja:** `gfx/pace_lib.mjs` `CARD_QSCALE = 4` for full cards; behind.py's cut-out card the same. The final film moves
0.3 dB (well under what crf 18 itself loses: 50.9 dB), cards ~2x smaller and decode ~40 % faster. Draft cards unchanged
(qscale 12, half size). Cards already drawn keep their files (the key does not hold the codec args); new or changed cards
get qscale 4.

**Koszt cykliczny:** `MB_PER_S.full` (60) stays as a safe upper bound; lower it after a long is drawn with qscale 4.
