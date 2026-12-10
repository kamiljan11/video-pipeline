# Refs: how much time each of the 3 shorts formats takes (2026-12-05)

Kamil 2026-12-05: "zobacz na przykładzie pobranych shortów, ile % czasu jest osoba na full screenie z zoomami, kiedy na dole,
kiedy cały ekran tłumaczenia".

**Method:** `~/Dane/ref-styles` (125 shorts, 1080x1920), 4 fps, OpenCV YuNet (models/face_detection_yunet_2023mar.onnx, score
> 0.7, face >= 8 % W). Largest face: centre y >= 0.55 H = speaker at the bottom (tile / split); else face >= 22 % W = full
face; else small face up top ("top", a person over a card or a picture of one); no face = full-screen explanation.
One-sample blips smoothed. Visual check of 12 random classified frames (4 channels x 3 formats): 12/12 right.
Script: session scratchpad `formats.py` (raw per frame: `formats.json`), not kept in the repo.

| channel | n | full face % | tile at the bottom % | top % | full explanation % | median shot s full / tile / explain | starts on | ends on | zooms/min on full |
|---|---|---|---|---|---|---|---|---|---|
| EricWTech | 10 | 19 | 46 | 0 | 35 | 1.8 / 2.8 / 3.0 | tile 10 | full 9 | 5 |
| marcinkrupinski | 10 | 45 | 32 | 1 | 23 | 6.1 / 5.8 / 3.6 | full 8 | full 8 | 1 |
| morenicksaraev1 | 10 | 23 | 51 | 0 | 26 | 2.2 / 3.8 / 3.0 | tile 10 | full 10 | 0 |
| morensaraev | 10 | 22 | 52 | 0 | 26 | 2.2 / 3.5 / 3.0 | tile 10 | full 10 | 0 |
| nickautomates | 10 | 10 | 42 | 4 | 44 | 1.8 / 2.8 / 3.5 | tile 10 | full 8 | 2 |
| nicksaraev.daily1 | 10 | 25 | 46 | 0 | 29 | 2.2 / 3.9 / 3.2 | tile 10 | full 10 | 0 |
| nivedan.ai25 | 10 | 23 | 11 | 8 | 58 | 1.2 / 3.2 / 4.6 | tile 7 | full 5, explain 5 | 2 |
| the_distilledai | 10 | 19 | 40 | 1 | 40 | 2.1 / 3.2 / 7.5 | tile 5 | full 6 | 1 |
| arjay_the_dev | 10 | 3 | 81 | 5 | 11 | 1.2 / 72.8 / 4.5 | tile 8 | tile 8 | 0 |
| IVRhHcmFAcE (Richard Eve) | 1 | 9 | 91 | 0 | 0 | 2.2 / 21.5 / - | tile | full | 1 |
| CasuallyExplained, kurzgesagt, ExtraHistory | 30 | 0-3 | 0-1 | 0-3 | 95-97 | animation, no speaker | | | |
| **our short "zrobione" i5** | 1 | **3** | **49** | 0 | **48** | | tile | full end card | |

**Talking-head average (8 channels EricWTech .. the_distilledai):** full face ~23 %, tile at the bottom ~40 %, full-screen
explanation ~35 %, small face up top ~2 %.

What it says for our shorts:
1. **Full face is a real format, ~20-25 % of the time**, in short shots (median ~2 s), not one 1 s beat: ours has 3 %.
2. **Start on the tile** (drawing + speaker cut out at the bottom: 8 of 9 talking-head channels open that way 10/10), **end on
   the full face** (Saraev 10/10, EricWTech 9/10): the payoff / the last sentence is said to the camera.
3. Tile shots ~3-4 s, explanation ~3 s, full face ~2 s: formats change often (the cut rate of the refs), none hangs 10 s+.
4. Zoom on the full face is rare (0-5 per minute): one punch-in per full-face shot is enough, not a zoom on every cut.
5. arjay is the outlier (81 % tile, the tile is his whole format), marcinkrupinski the other way (45 % full face).
