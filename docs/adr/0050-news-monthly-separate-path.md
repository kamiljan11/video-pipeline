# ADR-0050 — Monthly AI news as a separate path in `news/`

Data: 2026-12-11 | Status: accepted 2026-12-11, the November 2026 episode is made on this path (Kamil: "całość logiki jako osobną ścieżkę w video-pipeline, uważaj żeby nie mieszało się z tamtymi systemami") | Doors: two-way | Review: after the January 2027 episode made by the scheduled task

**Context:** the November 2026 episode of "Nowości ze świata AI" was built outside the repo (a session folder plus
`~/Dane/nowosci-ai`). It has nothing a camera film has: no recording of Kamil, a cloned voice, browser screen recordings,
its own gates (B1 collect, B2 blocks decided, B3 story strength, G1 voice, G2 record log, G3-G4 notes, G5 check_done,
G6 whole-film watch). The repo already holds paths 1-3 (podcast, Kamil's shorts, Kamil's longs), with other sessions
working on them in parallel. Kamil wants the news logic in the repo, run every month by a scheduled task, without the
paths mixing.

**Options:**
- Fold the news steps into `run_v4.sh` / `film_check.py` behind a plan key: one entry point, but every long and short
  then carries news branches, and a news change can break a camera film.
- Separate repo: no mixing at all, but the shared speech-to-text and music-bed tools would be copied and drift.
- **`news/` directory with its own entry, tests and CI step; the root never imports it, it imports nothing from the root.**

**Decision:** the third option.
1. All code of the path is in `news/` (Python, the recorder, shell entry points, the series thumbnail, `STYLE.md`,
   `AUTOMAT.md`), tests in `news/tests/`.
2. Isolation is a test, not a promise: `news/tests/test_isolation.py` fails when a root module imports `news`, or a `news`
   module imports a root module. Two root tools are run as separate programs (subprocess): `whisper_bin.py` and
   `music/make_beds.py`; their paths come from `news/paths.py` (the repo the code runs from, never another checkout).
3. Data stays outside the repo in `~/Dane/nowosci-ai` (`NEWS_DATA`): block registry, notes, history, candidates, one
   folder per episode. `news/paths.py` is the one module that knows these places.
4. Code runs from the repo; the episode folder is the working directory (`NEWS_EPISODE` overrides). An episode records the
   commit it was made with (`CODE_VERSION`), so a month can be rebuilt with the same code.
5. `docs/PATHS.md` lists every path and what each never takes from another; README and CLAUDE.md point to it.

**Consequences:** + no news change can reach a camera film; + one place to look for the path; − two copies of a few
helpers (YouTube description limits live in `news/description.py`, not `desc_check.py`); − the CI job installs pytest
for `news/tests` (the root suite uses unittest).

**Recurring cost:** one run a month on the laptop on Kamil's subscription (no paid API): about 1 h of GPU through
`gpu-job` (voice and voice check), about 20 min of screen recording, Kamil's review of the contact sheets.
**Success metric:** each month's episode reaches READY from the scheduled task without code changes; the January 2027
episode is the first check (Review above). **Assumptions:** sources stay readable without signing in; when a gate
stops the chain, the task reports and waits for Kamil instead of retrying.
