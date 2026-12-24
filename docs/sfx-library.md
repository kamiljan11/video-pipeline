# The sound library

The effects come from nine packs in the public domain (CC0). They are not in this repository. The sounds were chosen by ear, so
a film is never made with others by accident: when a file is missing, the run stops and names the folder and `VP_SFX_LIB`.

To try the pipeline without the library, ask for synthetic effects in the plan: `"sfx_source": "synth"`. They sound poorer.

## Get it

Download the archives, unpack each into a folder with the name below, all in `~/.local/share/vp-sfx-lib` (or anywhere, with
`VP_SFX_LIB=/that/folder`).

| folder | source | author |
|---|---|---|
| `kenney_interfaceSounds` | https://opengameart.org/content/interface-sounds | Kenney |
| `UI_SFX_Set` | https://opengameart.org/content/51-ui-sound-effects-buttons-switches-and-clicks | Kenney |
| `kenney_casino-audio` | https://opengameart.org/content/54-casino-sound-effects-cards-dice-chips | Kenney |
| `Digital_SFX_Set` | https://opengameart.org/content/63-digital-sound-effects-lasers-phasers-space-etc | Kenney |
| `swishes` | https://opengameart.org/content/swishes-sound-pack | artisticdude |
| `air_whoosh` | https://opengameart.org/content/air-whoosh | pyranostudios |
| `100-CC0-SFX_0` | https://opengameart.org/content/100-cc0-sfx | rubberduck |
| `sfx_100_v2` | https://opengameart.org/content/100-cc0-sfx-2 | rubberduck |
| `80-CC0-RPG-SFX_0` | https://opengameart.org/content/80-cc0-rpg-sfx | rubberduck |

Licence of all nine: CC0, read on their pages on 2026-12-14.

`python3 music/sfx_catalog.py --check` tells whether your folder gives the catalogue in `music/sfx_lib.json`; without `--check`
it writes the catalogue anew, for instance after you added sounds of your own to its rules.

## Switches

| variable | meaning |
|---|---|
| `VP_SFX_LIB` | the folder of the library (example file: `vp.env.example`) |
| `BED_SCALE=off` | a music bed outside the scale of accepted beds is let through; the log says what was wrong with it |

## When a check stops the film

| message | what to do |
|---|---|
| `FAILED sfx_audible`: too few sounds heard | raise `sfx_db` in the plan by the amount in the message, or give silent drawings a sound |
| `FAILED sfx_audible`: too many a minute, one family too often | drop `sfx` from small drawings, map things to their own sounds (`music/scene_sfx.py`) |
| `FAIL cut_edges`, `C13` | the cut lies in speech: move the edge in the plan's `cut_fix` to the pause named in the message |
| `FAILED broken_words`, `C15` | a word was kept in two halves: put its whole time into one keep, or leave it out |
