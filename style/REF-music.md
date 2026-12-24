# REF music — what bed the reference shorts use (measured 2026-12-13)

Measured on the first 60 s of 5 shorts from each of 12 channels and of our own 8 published shorts: voice and music separated
(Demucs htdemucs, two stems), tempo and level with librosa, genre with the AST AudioSet tagger. Only the numbers are kept: no recording,
no channel names. The tagger takes sound effects for instruments, so read the genre, not the instruments.

| | range of the channel medians |
|---|---|
| tempo | 95-123 BPM |
| bed under the voice | most 18-27 dB; ours 18-30 dB |
| share of the time with music | 0.7-1.0 on seven channels, 0.5 or less on the other five |
| genre | electronic on most, orchestral or soundtrack on the rest |

## What it says for the style cards (music/style_cards.json)
- Tempo: ref channels sit at 95-123 BPM (median per channel); cards span 80-122 -> in range, lofi_focus (80-92) is the slow outlier.
- Level: most channels keep the bed 18-27 dB under the voice; ours (02-09) 18-30 -> the -18..-25 target holds.
- Genre: electronic (most) and orchestral / soundtrack underscore -> tech_pulse and doc_tension cover both.
- Some channels barely use music (music in a fifth of the time or less): no music is a valid choice, not a gap.
