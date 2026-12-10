# ADR-0037 — Blender (headless) renders library icons as 3D props

Data: 2026-12-04 | Status: odrzucone 2026-12-05 (zastapione stylem paper 2D, gfx/prop_art.mjs) | Drzwi: dwukierunkowe | Przeglad: 2026-12-18

**Wynik przegladu 2026-12-05:** Kamil po shorcie "zrobione" i1 (propsy z Blendera): "straciłeś styl, tam nie było takiego
dziwnego 3d". Propsy rysujemy w gfx/prop_art.mjs (paper B, ten sam styl co guru); gfx/blender_prop.py zostaje tylko jako
narzedzie bake-offu, nie w filmach. Zasada w docs/DIRECTION.md.

**Kontekst:** drawing bake-off (docs/designs/2026-12-04-drawing-bakeoff.md): flat library icons (B, ADR-0036) look corporate and
empty; the same icons extruded and lit in Blender (E, E2, E4) look like the 3D toy icons of the reference shorts.
Kontekst powstania: prototype · 1 person + agents · shorts only · priority = premium look at zero cost.

**Kryteria:** (1) free, local, scriptable without a window (an agent drives it); (2) the prop keeps our palette exactly;
(3) render cost per prop and per film stays small.

| Kryterium (waga %) | A: flat SVG icons only | B: Blender headless (apt) | C: AI image model (ComfyUI) | komentarz |
|---|---|---|---|---|
| Free, local, scriptable (40 %) | 5: nothing new | 5: Ubuntu repo, `blender -b -P` Python | 3: works in a community ROCm container, nightly builds | |
| Palette exact (30 %) | 5: currentColor | 5: material colour from hex, Standard view transform | 2: colours drift, needs a snap step | |
| Premium look (30 %) | 2: flat, empty (frames of B) | 4: lit 3D toy icon (frames of E4) | 4: richer, less consistent | C still under test |
| **Suma wazona** | 4.1 | 4.7 | 3.0 | |
| Koszt | 0 | ~2 s per prop, Blender ~600 MB installed; Koszt cykliczny: 0 zł/mies | GPU minutes, ~22 GB image + 21 GB weights | |

**Decyzja:** props for metaphors are rendered once per film by `gfx/blender_prop.py` (Phosphor fill SVG -> extruded, bevelled,
lit, EEVEE, transparent PNG) into the film's work dir and used as `"src": "file:..."` prop pieces. The film render itself needs no Blender.

**Rozwazone alternatywy:** A = the look Kamil called too flat; C = kept as a bake-off variant until its renders are compared;
Spine/Rive/After Effects = paid or no Linux.

**Konsekwencje:** + premium props in our palette at no cost; − one optional system tool (apt); one material per prop for now
(the magnifying glass has no separate glass), a second material is the next step.

**Powrot do zalozen:** Kamil's pick after watching B/E/E4/C -> przyjete or odrzucone.
