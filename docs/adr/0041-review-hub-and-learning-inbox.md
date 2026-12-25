# ADR-0041 — One preview page for all shorts + every sent note becomes a gate before the next full render

Data: 2026-12-05 | Status: przyjete (agent, polecenie Kamila) | Drzwi: dwukierunkowe | Przeglad: 2027-01-05

**Kontekst:** Kamil 2026-12-05: "dopisujesz kolejne w tym samym local hoscie ... dla kazdego osobne okienko komentarzy ...
zmniejsz rozciagniecie" and "przycisk wyslij notatki popraw ... zeby caly system sie przy okazji uczyl, zeby takiego bledu
juz nie powtorzyc". Before: one `review_player.py` server per short on its own port (links died, pages stretched to the
full width); a note was fixed in one film and nothing stopped the same mistake in the next one.

**Kryteria:** (1) one link for every short in production; (2) a note cannot be lost or silently dropped; (3) a lesson is
enforced by code, not remembered; (4) cost per note stays small (no new gate for a one-film typo).

| Kryterium (waga %) | A: page per short + notes file only | B: hub + inbox, readiness `--full` blocks until each note has an item | C: hub + a model reads notes and writes gates itself |
|---|---|---|---|
| One link (25 %) | 1 | 5: `/` lists every registered short, newest first | 5 |
| No lost note (25 %) | 3 | 5: button appends each note once to `style/kamil_inbox.jsonl`, marks it only after the write | 3: model output can skip one |
| Enforced lesson (35 %) | 1 | 4: item with `inbox` ids + gate (readiness checks the token exists and the loop runs it) | 3: unreviewed generated gates |
| Small cost (15 %) | 5 | 4: `one_off` + `fixed` for a film-only fix, listed for Kamil | 2: model call per note |
| **Suma wazona** | 1.95 | 4.5 | 3.30 |

**Decyzja:** B. `review_player.py hub` (port 8790, unit `vp-review-hub`, registry `~/.local/state/vp-review/hub.json`
under flock; a broken registry is moved to `hub.json.broken-<ts>`, never overwritten). `run_short.sh <work> dry` registers
the short (`review_player.py add`) and restarts a hub that runs other code (`/hub` returns `code` = sha1 of
review_player.py). The hub answers only Host/Origin 127.0.0.1 / localhost on its port (DNS rebinding). "Wyślij notatki:
popraw" writes each note once to the inbox (local, gitignored: the repo is public); `readiness.py --check --full` (every full `run_short.sh`) fails with
`INBOX <id>` until an item in `style/readiness_kamil.json` carries that id and a gate, or `one_off` (why) + `fixed`
(where the film was fixed). Dry runs go on, so production never waits.

**Koszt cykliczny:** per sent note one item in readiness_kamil.json (+ a gate or a one_off line). Kamil reads one_off items
in `docs/PRODUCTION-READINESS.md`; a one_off that repeats in two films should become a gate.

**Odrzucone:** C (model writes gates) — a gate nobody reviewed is a gate nobody trusts; the loop already has pg-review.

## Update 2026-12-24: a page for each short, and "Git"

- `/` is a short list, the shorts that wait first, each with its state; it refreshes itself. A short has a page of its own, `/s/<id>/`, so
  the films of the others are not loaded. Old links (`/#s-<id>`) lead there.
- **"Git, renderuj w pełnej jakości"** (`G`, once more takes it back; `POST /git`, `/ungit`) = watched, nothing to fix. It is the same state
  the old button gave without notes (`done` + `edl_sha`), so `review_gate.py` did not change for it. It is no consent to publish. The
  page refuses it (409) while a note has no `fixed`, when the preview on the page is older than the file, and when the cut changed since.
- Deleting the last note takes `done` back: a deleted note does not open the full render, only the button does.
- Space only plays and pauses; `T` or "Popraw" opens a note.
- The hash of the cut leaves out the keys the music writes into the EDL (`music`, `sfx`, `music_source`): they come after the preview.
