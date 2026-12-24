# ADR-0061 — Films drawn from a script live in `film3d/`, one folder per film, checked before they are called finished

Date: 2026-12-24 | Status: proposed | Doors: two-way | Review: when the author's next film of this kind is made with it

**Context:** The author makes short films without a camera: a script, a generated voice, a 3D set or pictures, drawn texts. They
were made in a private project next to this one. Its scripts carry paths of one laptop, the voice of one person, texts of films
that are not out yet and measurements of other creators' films, so it cannot be published as it is. In this repository the only
3D part was a renderer for single props (`gfx/blender_prop.py`).

**Options:**
- Copy the scripts and clean them line by line. Closest to what made the films, but most of the length is the author's own
  process (approvals, comparison with one reference film, his queue), and a stranger could run none of it.
- Describe the method in a document. Nothing leaks, nothing runs.
- **Write the method again as a small program with one settings file per film, and take over the measured limits and the gates.**

**Decision:** the third. `film3d/make_film.py` runs the steps; a film is a folder with four files. The parts that change most are
data: the voice is any program that writes a wav file, the sound table is JSON, colours and lengths stand in `film.json`.
Everything hard to change sits in one place each: the map between written and real time in `clock.py`, the look of the 3D set in
`blender/kit.py`, the limits next to the gate that uses them.

- The voice sets the time and the picture follows. The 3D plate is rendered once, in written time.
- Gates run as early as they can: voice, captions and sounds before the first render, the picture after the last one.
- A gate measures the finished thing, not the plan: words are heard in the voice, captions are read off the page, sounds are
  found in the mix.
- "Refused" and "could not be measured" are different results. Only the first is a verdict, neither is a pass.
- `film3d/` uses one part of the rest of the repository, the sound library. The paths for recordings do not know about it.

**Consequences:** Two versions exist until the author's own films move over: the private project stays the one his films come
from, and a fix there has to be brought here by hand. The author's comparison with a reference film shot by shot is not here,
only the check of its motion. CI runs the whole example with a hum as the voice and drawn plate frames, so it proves the
chain and the gates, not Blender and not the speech recognition. Recurring cost: 0, everything runs on the user's computer.
