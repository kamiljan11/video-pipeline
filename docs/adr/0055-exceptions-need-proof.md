# ADR-0055 — A check that is wrong about a word is answered with proof, not switched off

Date: 2026-12-15 | Status: accepted | Doors: two-way | Review: after ten films cut with these keys

**Context:** the cut checks (`transcript_check.py`, `edges.py`) compare what whisper heard. In a film of more than two hours they
were wrong in a few honest cases: a second take said the same thing in other words, a name was misheard when its two halves were
heard apart, a moved edge skipped nothing but fillers. A switch that turns the check off would have let real faults through too.

**Decision:** each case gets a plan key or a rule that carries its own proof, and the check verifies the proof on every run.

| case | what the plan says | what the check verifies |
|---|---|---|
| a retake said again in other words | `retake_covered`: each point of the cut take, quoted, and the kept words that say it again; a synonym is declared | the quote is in the cut take, the range is kept and holds the quote's words, every sentence that carries content is mapped |
| a word whisper mishears in its halves | `c15_heard`: a checksum of the kept sound around the word, what whisper hears there, and why it is fine | the sound is still the same, whisper hears the same now, and the word as often as the plan says it |
| an edge moved over a stumble | nothing | every skipped word that carries content is said again within 10 s of kept sound; fillers may go; "nie" (not), numbers and names never |
| content the owner wants out | his dated words as the reason of the cut | the date and the words are there |

**Consequences:**
- An exception stops holding by itself when the cut, the recording or the hearing changes.
- A word counts as said again wherever it falls in those 10 s, not in the same place: listen when a short word is named.
- The word lists (fillers, inflection by the first five letters) are Polish.
