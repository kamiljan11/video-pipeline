# ADR-0036 — Icon libraries (Phosphor, Tabler) as the source of drawn props

Data: 2026-12-04 | Status: proponowane | Drzwi: dwukierunkowe | Przeglad: 2026-12-18

**Kontekst:** Kamil 2026-12-04: the drawing variety must match the reference shorts (icons, illustrations, metaphor props).
Our cards draw ~30 piece kinds written in code and no prop library, so every short looks like "UI paper cards".
Kontekst powstania: prototype · 1 person + agents · shorts only · priority = variety without a style mix.

**Kryteria:** (1) free and licence-safe for an automated pipeline (no ban on automated download / AI use);
(2) one consistent line style that can be recoloured to our palette; (3) works offline, pinned, inside the existing SVG + GSAP render.

| Kryterium (waga %) | A: nothing (code-drawn only) | B: Phosphor + Tabler (npm, MIT) | C: unDraw / OpenMoji | komentarz / ryzyko |
|---|---|---|---|---|
| Licence safe for automation (40 %) | 5: nothing new | 5: MIT, project-local | 1: unDraw bans automated download and AI use; OpenMoji CC BY-SA share-alike | C fails the veto |
| Variety of props (35 %) | 1: ~30 kinds, no objects | 4: ~1.2k Phosphor + ~7k Tabler SVG, 6 weights | 4: many illustrations | |
| Style consistency (25 %) | 4: one hand | 4: one stroke grid per set, recolour by palette snap | 2: mixed styles | mixing B sets needs style_check |
| **Suma wazona** | 3.4 | 4.4 | — (veto) | |
| Koszt | 0 | +~15 MB node_modules, pinned versions | — | |

**Krok 0 — veto:** a source that bans automated download or AI use (unDraw) or forces share-alike on the video (OpenMoji) is out.

**Decyzja:** add `@phosphor-icons/core@2.1.1` and `@tabler/icons@3.55.0` as exact-pinned dependencies; props are read from
`node_modules` at render time, recoloured to the palette and animated with the existing GSAP seek path.

**Rozwazone alternatywy:** A (keep code-drawn only) = the variety problem stays; C = licence veto; Lottie animated icon packs =
licence per pack unclear, kept for a later decision.

**Koszt cykliczny:** 0 zł/mies (npm, offline).

**Konsekwencje:** + hundreds of metaphor props at zero cost, offline. − two more dependencies to keep pinned; two sets with
different stroke grids can mix in one short -> a `style_check` gate (palette ΔE, stroke width, one family per short) is part of
the drawing bake-off (docs/designs/2026-12-04-drawing-bakeoff.md). Reversible: remove the packages, the render falls back to A.

**Powrot do zalozen:** after the bake-off (Kamil's pick) -> przyjete or odrzucone.
