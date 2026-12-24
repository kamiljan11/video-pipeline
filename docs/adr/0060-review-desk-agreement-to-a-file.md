# ADR-0060 — A review desk apart from the preview hub; "publish" is an agreement to one file

Date: 2026-12-24 | Status: accepted | Doors: two-way | Review: 2027-03-31

**Context:** voices, drawings and finished films were judged in a chat: a file sent there, an answer like "the second one, but quieter
at the end". Seconds got lost, questions came twice, and nobody could say later which version somebody had agreed to. The preview hub
(ADR-0041) covers shorts while they are made, and is tied to how this pipeline makes them.

**Decision:**
1. A separate page, `desk/`, that knows nothing about the pipeline: any file, one question, verdicts in a file. Standard library and
   ffmpeg only, 127.0.0.1 only.
2. **An agreement belongs to a content.** The checksums of film and cover are part of the question. `desk.py agreed ID` compares them again
   and is the only thing a publishing script may ask. The desk itself publishes nothing.
3. The page says what is meant, "agree" or "take back", never "the other way round": pressed twice, repeated after a lost answer or in an
   old tab, the result is the same.
4. The week is worked out from a list of films (`desk/plan.py`), not typed; the order of the list is the priority.
5. The English text is the key of its translation. A text without a translation shows in English instead of a code.

**Rejected:** more buttons in the preview hub (it would tie judging a voice to a render folder); a database (a folder per question can be
read, copied and repaired by hand); a password (one person on their own computer; the limit is named in the README).

**Consequences:** + a swapped film or cover does not go out under an old agreement (a program on the same computer could still press
"Go" itself: this guards against mistakes, not against an attacker); + any tool can ask; − two pages to know about; − checking a film of
several GB takes seconds each time.

**Rollback:** revert the commit; nothing else in the repository imports it.
