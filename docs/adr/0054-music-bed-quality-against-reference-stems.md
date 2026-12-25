# ADR-0054 — A music bed's production is measured against the music under the reference channels

Date: 2026-12-14 | Status: accepted | Doors: two-way | Review: once 5 or more clean stock tracks are on disk

**Context:** Kamil 2026-12-14 (NOTES_LOG 215) wanted beds produced to the quality of good stock music: "musisz sobie miec
jakas skale porownania do stockowych muzyk wysoko ocenianych ... jak nie pewny to utrzymuj muzyke ciszej". `bed_scale.py`
stops a drone and a swelling bed; nothing checked how a generated bed is produced.

**Options:**
- Listen by ear only: a person's time on every bed, and no rule that carries to the next film.
- Download stock tracks as a scale: licences to buy and keep; none on disk today.
- **`music/bed_quality.py` against the music separated (Demucs) from 40 videos of the 10 reference channels. Chosen:** the
  same material as `style/REF-music.md`, and only numbers are kept.

**What is judged:** the separated music is a bed as it sits in a finished video (under a voice, ducked, with sound effects), so
a calibration on four of our own beds, measured both raw and separated from their mix, decides what can be compared. Only
measures that move 1.5 dB or less on that way are judged: `tilt_db` (low against mid power) and `width_db` (side against mid).
Loudness, true peak, loudness range, crest and the high band are reported only. A window (the opening 60 s, 10 s after each
join, every 5 min of a long) fails when both judged measures fall outside p10-p90 of the references; `make_beds.py` then
stops and asks for another seed or card, or a lower `music_db`.

**Consequences:**
- It is a gate for production (bass balance, stereo width), not for taste: it does not predict which style a person accepts.
  Taste stays with the style cards (ADR-0052) and an ear.
- The scale is data, `music/bed_refs.json`: one row of numbers per reference, no recording, no channel names.
  `bed_quality.py --build-refs` makes one from your own references; it needs Demucs and a certain folder
  ([music-scale.md](../music-scale.md)).
- `BED_QUALITY=off` lets a bed through and the log says what was wrong with it.
- Cost: none (ffmpeg and numpy, on the machine), seconds per window.
