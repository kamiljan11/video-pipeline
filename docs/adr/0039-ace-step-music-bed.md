# ADR-0039 — Music bed from ACE-Step 1.5, our synth as the fallback

Data: 2026-12-05 | Status: przyjete (agent; odsłuch Kamila na i9) | Drzwi: dwukierunkowe | Przeglad: 2027-01-05

**Kontekst:** our bed is numpy synthesis (`music/gen_music.py`, 6 palettes). Kamil rejected it twice (NOTES_LOG 47
2026-11-15 "inne źródło muzyki niż własny syntezator", 60 2026-11-22 "ciągle tę samą muzykę"). The bakeoff 2026-11-22
(`~/Dane/bakeoff/acestep`, research MUSIC-GAP) installed ACE-Step 1.5 and generated 3 tracks, but nothing wired it in. Kamil
2026-12-05: "co tam masz poinstalowane i nie popodpinane ... nie chcemy zostawiać rzeczy, które staramy się ulepszyć".

**Kryteria:** (1) the sound (real instruments, a new genre per film); (2) the film never waits on a broken engine; (3) cost
and licence; (4) Content ID risk.

| Kryterium (waga %) | A: numpy synth only | B: ACE-Step per film, synth fallback | C: library tracks (YouTube Audio Library) |
|---|---|---|---|
| Sound (40 %) | 2: sine/saw timbres, rejected twice | 4: produced instrumentals from a text prompt, BPM/key/length | 4: real tracks, fixed length |
| Never blocks (25 %) | 5 | 4: any failure -> synth bed + message (`make_beds.py`) | 3: manual pick, retarget to length |
| Cost / licence (20 %) | 5 | 4: MIT code and weights, local CPU ~3 min per 60 s, cached | 4: free, licence per track |
| Content ID (15 %) | 5: nothing to match | 2: training data not disclosed, check per published track | 3: known tracks can be claimed |
| **Suma wazona** | 3.8 | 3.7 | 3.6 |

**Decyzja:** B as a per-film option, `music_engine` in the plan (`music/ace_bed.py`). A has the top sum (3.8) but fails
criterion 1 as a knock-out: Kamil rejected its sound twice (NOTES_LOG 47, 60), so a sound of 2 is not a score but a no;
of the options that pass it B (3.7) beats C (3.6). A stays the default and the fallback. Content ID: a film with
`music_source: "ace"` (edl, music ledger) gets a private upload + YouTube Studio Checks before it goes public (Kamil's action,
RUNBOOK).

**Instalacja (czysta maszyna):** `ACE_HOME` (default `~/Dane/bakeoff/acestep`): `git clone https://github.com/ace-step/ACE-Step-1.5 $ACE_HOME/src && git -C $ACE_HOME/src checkout ca1e85f` (commit tested 2026-12-05; a newer one = a new A/B listen before it renders a film),
venv python 3.12 in `$ACE_HOME/.venv`, torch CPU wheel from download.pytorch.org, requirements from `requirements-rocm-linux.txt`,
the package with `--no-deps`; weights `ACE-Step/Ace-Step1.5` (Hugging Face, MIT, ~9.4 GB) into `$ACE_HOME/src/checkpoints`
(acestep-v15-turbo, vae, Qwen3-Embedding-0.6B). Generation runs offline (`HF_HUB_OFFLINE=1`). Bakeoff record: research
MUSIC-GAP-2026-11-22 §"Instalacja".

Koszt cykliczny: 0 zł/mies (local CPU, cache `~/.cache/ace-beds`).

**Konsekwencje:** + a new genre per film, real instruments; − 12 GB on disk, ~3 min CPU per minute of music, one more venv
outside the repo, a Content ID check per published film; moods (`music_moods`) are not followed by ACE yet (one track per film).

## Zmiana 2026-12-06 — longs: ACE in parts, a failure stops the film

**Kontekst:** the 2026-12-06 long (2233 s) asked for ACE, but `request()` refused beds over 600 s, `make_beds.py` fell back
to the synth bed without a word, and `film_check long.music_engine` measured a 30 s bed, so it passed. Kamil 2026-12-06:
"czy realnie sie generuje unikatowa muzyka z silnikiem ktory mamy na longach?" and "póki nie zrobi to nie puści dalej".

**Decyzja (zastępuje "never blocks" i "any failure -> synth bed" wyżej):**
- A bed over `ONE_RUN_S` (600 s) is made in parts of exactly `PART_S` (540 s), seeds `seed+i`, joined by `XFADE_S` (6 s)
  `acrossfade` qsin (`ace_bed.parts`, `stitch_cmd`); `MAX_S` = 3600 s. The parts do not depend on the film's length, so a
  re-cut long reuses its cached parts.
- `ace_bed.bed_or_stop()` (called by `make_beds.py`): a bad field, no venv, a generation error or the timeout
  (`max(3600, 6 x seconds)`) stops the film with SystemExit. Only `ACE_FALLBACK=synth` in the environment (a person's choice
  for one run) draws the synth bed; `edl.music_source` says which bed plays.
- `film_check long.music_engine` checks the request at the film's real length and that the venv is there (fail, no warn).

**Konsekwencje:** − a 31-min long costs ~5 parts x ~25 min CPU (~2 h) before its first render; run it in its own
`systemd-run --user` unit ahead of time (cache `~/.cache/ace-beds`); − a broken ACE now stops the long instead of shipping
the synth bed: the fix is ACE or a deliberate `ACE_FALLBACK=synth`. Tests: `tests/test_ace_bed.py` (parts, crossfade, stop,
fallback only when asked, ACE's own run limit `gen_timeout` = 8x the part: its default 600 s killed the first 540 s part), `tests/test_film_check.py::test_each_hard_long_gate_fails_its_own_mutation`.
