# ADR-0040 — Production readiness: every remark and lesson is a gate the shorts loop runs, or a named reason

Data: 2026-12-05 | Status: przyjete (agent, faza A dyrektywy Kamila) | Drzwi: dwukierunkowe | Przeglad: 2027-01-05

**Kontekst:** Kamil 2026-12-05: "upewnij się, że bramki są wyczulone na problemy, które zgłaszam + ponad to, co wychodzi z
analiz tych innych kreatorów". Audit the same day: `run_short.sh` ran neither `film_check` nor `music_check`, `head_check`,
`retake_check` or `style_diff`; 26 creator lessons pointed at checks that only reported (checklist `level: warn`,
`style_diff` exit 0, scene_check FILL); 16 NOTES_LOG rows were still "do zrobienia". A remark was "done" on paper.

**Kryteria:** (1) a gate that is renamed, deleted or left only reporting turns red by itself; (2) nothing is skipped
silently; (3) a rejected item and an item waiting for its form are told apart; (4) no new paperwork per short.

| Kryterium (waga %) | A: a hand-kept list in a doc | B: data lists + readiness.py derives each state from the code | C: one test per remark only |
|---|---|---|---|
| Turns red alone (40 %) | 1 | 4: token outside comments, the gate's own switch (checklist level, `--plan`), run by `run_short.sh` | 4 |
| Nothing silent (25 %) | 2 | 5: open / deferred / skipped / done, each with its reason | 2: a remark with no test is invisible |
| Rejected vs deferred (20 %) | 3 | 5: `skip` vs `defer`, `--phase D` fails on deferred | 1 |
| No paperwork per short (15 %) | 2 | 5: lists change only with a new remark or lesson | 4 |
| **Suma wazona** | 1.80 | 4.6 | 2.90 |

**Decyzja:** B. `style/readiness_kamil.json` (Kamil's remarks, NOTES_LOG rows) and `style/readiness_refs.json` (creator
lessons) hold `gate: {file, token, kind}` or `skip` (rejected, with the reason) or `defer` (the phase that builds the
gate). `readiness.py` derives the state; `run_short.sh` runs `readiness.py --check` first; `tests/test_readiness.py`
fails pytest while any item is open; `python3 readiness.py` writes `docs/PRODUCTION-READINESS.md`; `--phase D` (full
production) also fails on deferred items. A NOTES_LOG row "do zrobienia" no item covers is open.

**Bramka typu test (pg-review r2):** `run_short.sh` runs no test, so a gate of kind `test` names ONE test (its token
occurs once in the test file, not a shared assertion) and `covers`: the loop file whose behaviour it pins; that file must
be in the loop (named in `run_short.sh`, under `gfx/`, or imported / started by a script it names). CI runs the test.

**Zamykanie deferred:** every `defer` names `defer_phase` (B or C), else the item is open. The phase named closes it at its
end: a gate (done) or a `skip` with a measured reason, decided by that phase's session (dyrektywa: decide, don't ask;
the phase report lists each closure for Kamil). A deferred Kamil remark closes only with a gate in the shorts loop, or a
skip carrying `measure_proof` (a measurement with its file, not an opinion; orchestrator 2026-12-05); `readiness.py`
keeps one without it open. A deferral that is really a choice with no measure (R54 60 fps) is
decided now as a skip, not carried.

**Koszt cykliczny:** 0 zł (no accounts, no keys). Per new Kamil remark: one NOTES_LOG row, one gate + its test, one JSON
item (~10 min of a session); `readiness.py --check` adds < 1 s to each short; pytest fails while an item is open.

**Limit:** `short.standalone` (phase B) proves a named read of the exact cut (hash of its words, "reader" field), not that the reader was independent: the RUNBOOK gives the sheet to a fresh-context subagent. "done" proves the gate is present, armed and run, not that it catches the problem: that is the gate's test
(failing on the old case, NOTES_LOG row). Phase C (2026-12-05) closed the last 16 deferred items; K29, K39, K60 and K11 rest on word lists in data (`FACT_CUES`, `BACK_CUES`, `style/hook_lint.json` tension, `style/names.json`): a cue the list misses passes, and a cue with another meaning needs the thought's stated reason (`source_why`, `back_why`, `logo_why`). The lists grow with each missed case (NOTES_LOG row). **Jak dodać uwagę Kamila:** NOTES_LOG row -> the gate + its test -> an item in
`readiness_kamil.json` with `notes_log` -> `python3 readiness.py`.
