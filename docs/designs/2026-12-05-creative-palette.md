# Creative palette: how many ways we have to draw an idea, and what to add (2026-12-05)

Kamil's question: "how many forms of presenting an idea do we really have (not just line/bar charts)? Where can creativity come from? Think of iconographics and infographics and turn them into animations."
Short answer: **33 idea-forms in code today, but only about 4 of them draw a metaphor (grid, flow, node, prop). The rest are numbers, UI mocks and typography.** This doc proposes **30 new forms (63 in total)**, **affordances for the 9 drawn props**, and a **meaning -> form selector** so that no template repeats within a short.

**Status after phase C (2026-12-05, built and gated):** prop affordances for all 9 drawn props (PROP_CAN, `hangingProps`), kinetic big word (depth + verb, K50), `unveil` withhold-and-reveal (K52/R45), state change per 15 s (R42), camera move onto one element per short (`focusProblems`, N68), a form under the caption band (K24), fact / way-back / logo rules in `scene_map.py` (K29, K39, K11, `style/names.json`), hook killer `flat` (K60). The new form catalogue below (N1-N30) is the backlog for phase D shorts: each form is built when a short's thought needs it, with its scene_check rule and test.

## 1. Inventory (counted from code, 2026-12-05)

Sources: `gfx/scene_lib.mjs` (`KINDS` 34, `EXPLAIN` 15, `PIECES` 34 keys), `style/capabilities.json` (`card` 15, `piece` 34, `bg` 4, `anim` 7), `gfx/prop_art.mjs` `PROPS` 9, `gfx/prop_acts.mjs` `ACTS` 8 + `PROP_CAN` 1, `scene_map.py` `SHAPES` 11 / `DEVICES` 4 / `HELPERS` 7.
Raw parts: 34 piece kinds + 15 card kinds + 9 drawn props + 8 generic acts + 1 part affordance (barrier close/open). Icon libraries available to `prop` (node_modules): Phosphor duotone 1512, Tabler outline 5525, Lucide 1539.

### 1.1 Distinct idea-forms: 33 (helpers and framing cards not counted)

| Group | n | Forms (code name) | What they can say |
|---|---|---|---|
| Quantity | 6 | `big`, `stat` (+ `count` card), `bar`, `bars` (incl. dumbbell v -> b), `grid` (waffle, 1 tile = 1 unit), `steps` (N / total pill) | how much, how many, ratio, progress |
| Structure / process | 3 | `flow` (numbered steps, packet, fail), `timeline` (lanes + now-line), node graph (`node` + `you` + `line`) | sequence, duration, relation |
| Comparison / choice | 4 | `table` (rows, cell set), `quiz` (A-D, share), `toggle` (on/off), `fan` (option cards) | which one, before/after value, options |
| UI / proof artefact | 10 | `win`, `file`, `term`, `code`, `chat`, `form`, `panel` (screenshot + crop zoom), `post` (comment card), `quote`, `web` card (live page + marker) | "here is the real thing" |
| Text as image | 8 | `say` (kinetic line), `head`, `chip`, `maxim` (typed), `kw`, `lower` define, `list` card, `chap` roadmap | the words themselves |
| Object / metaphor | 2 | `prop` (9 drawn props or 8.5k icons + 8 acts), `meme`/`sticker` | what the sentence pictures |

Not counted as forms: helpers that mark another piece (7: `ring` circle/box/underline, `stamp`, `check`, `cursor`, `tag`, `line` arrow, highlighter `mark`), framing cards (`cta`, `end`, `float`, `note`, `slide`, `text`, `scene` container), backgrounds (4), looks (`paper`, `glow`).

### 1.2 What the count hides

- **Only 4 forms draw a picture of the meaning**: `grid`, `flow`, node graph, `prop`. Of the 14 non-UI, non-text forms, 10 are chart or widget templates that draw any sentence of a shape (`TEMPLATE_KINDS` in `scene_map.py`).
- **Data-viz gaps against the FT Visual Vocabulary's 9 relationships** (deviation, correlation, ranking, distribution, change over time, magnitude, part-to-whole, spatial, flow): we cover magnitude (`bars`, `big`) and part-to-whole (`grid` only). We have **no line/trend chart, no pie/donut, no ranking reorder, no distribution, no map/spatial, no Sankey/flow-split, no deviation**.
- **Infographic-canon gaps**: no Venn, 2x2, funnel, pyramid, tree, cycle, iceberg, ladder, balance, gauge, bridge/gap, layers, before/after wipe, magnifier lens, blur reveal, calendar, clock.
- **Props are verbs-poor**: 9 drawn props, 8 generic gestures (enter, move, hop, strike, roll, shake, spin, exit), and only 1 prop (barrier) does what the object does (`PROP_CAN`). NOTES_LOG 115: "brakuje kontekstu, jak dana grafika powinna się zachowywać".
- **The refs say charts are rare, objects are frequent** (`~/Dane/ref-catalog/2026-12-05/report.json`, 120 shorts): `chart` 2.9 % of screens (11.7 % of shorts), `diagram_flow` 1.5 % (13.3 %), `number_stat` 1.2 % (17.5 %), `list_cards` 2.8 % (17.5 %), while `graphic_full` 29.9 % and `split_graphic_face` 32.5 % of screens. Motion catalogue (`2026-12-05-ref-motion-catalog.md` 1.2) shows what that graphic time is: objects doing things (scissors cut a tag, red slash across a logo, door opens, shield deflects a virus, club swings, knife chops, counter runs over a scrolling map, zoom into a planet). **More value per hour sits in metaphor forms and prop acts than in more charts.**

## 2. Where creativity comes from (sources a selector can use)

| # | Source | What it gives | Use in the pipeline |
|---|---|---|---|
| S1 | **The sentence's main verb** | the act: rośnie / spada / pęka / blokuje / filtruje / łączy / ukrywa / wyprzedza | the verb picks the animation beat, the noun picks the object; "the verb it performs on the word" is the core rule |
| S2 | **Polish idioms that are already pictures** | wąskie gardło, efekt domina, błędne koło, góra lodowa, kropla w morzu, kula śnieżna, dźwignia, most, przepaść, szklany sufit, czarna dziura, pod lupą, na wadze, puzzle | idiom -> form lookup table (sec. 3 triggers); the most "creative" pictures are literal idioms |
| S3 | **Dan Roam's 6 ways of seeing** (who/what -> portrait, how much -> chart, where -> map, when -> timeline, how -> flowchart, why -> multi-variable plot) | a question the sentence answers -> a family | first split of the selector (sec. 5) |
| S4 | **FT Visual Vocabulary** (9 data relationships) | completeness check for numeric sentences | gives trend, ranking, distribution, deviation, flow forms |
| S5 | **Isotype (Neurath)**: one pictogram = a fixed unit, repeated, never scaled | countable quantities people feel | `isotype` = our `grid` with an icon per tile |
| S6 | **Reference creators** (`style/REF-shorts-*.md`, motion catalogue) | objects acting, scale zooms, wipes, counters | prop affordances, `scale_zoom`, `before_after` wipe |
| S7 | **Icon libraries we already ship** (8.5k icons) | any noun as a pictogram | isotype units, funnel items, map pins, comic panel props |

Note: the How -> flowchart and Why -> multi-variable plot pairs are from the book; the fetched reviews confirm only the four others and the "six ways" structure.

## 3. Proposals: 30 new forms

Spec shape for all: `{"k": "<form>", "at": s, ...fields, "beats": [[s, "<verb>", ...]]}`; every beat sits on a spoken word (`SYNC_EARLY/LATE` as now). Effort: S = one piece writer + check + test (half a day), M = new geometry or masking (1-2 days), L = layout solver (3+ days).

| # | Form | Meaning trigger (PL examples) | Beats: enter -> verb on the word -> hold | Spec fields | Effort | Value vs refs |
|---|---|---|---|---|---|---|
| N1 | `kinetic_word` (type as image) | the key word IS the verb: "ciężkie", "pęka", "rośnie", "znika", "rozpada się", "spada" | word lands -> word does its verb (sinks, cracks in two, swells, dissolves to dust, falls) -> hold the result | `text`, `verb` (sink/crack/grow/shrink/melt/shatter/shake/fall/stretch/split), `on` | S | high: catalogue "extruded title scales off", cheap, works on any sentence with a strong verb |
| N2 | `isotype` | "co trzeci", "1 na 10", "9 z 10 firm", "tysiące ludzi" | icons drop in rows -> the counted ones change colour/fall out -> hold | `icon`, `n`, `cols`, `unit` label, `mark`: [[s, k, tone]] | S (extends `grid`) | high: Isotype canon, makes % human |
| N3 | `trend` (line chart) | "rośnie", "spada", "od 2020", "z roku na rok", "trend", "załamanie" | axes draw -> line draws with a dot head on the word -> annotation flag at the turn | `pts` [0..1], `labels`, `flag`: [[s, i, text]], `tone` | S | high: biggest data-viz gap |
| N4 | `before_after` wipe | "przed / po", "było / jest", "zamiast", "zmieniło się" | "before" state -> divider slides across on "po" revealing "after" -> hold split | `before`, `after` (piece specs or img), `wipe_at`, `dir` | S | high: catalogue diagonal/sheet wipes |
| N5 | `gauge` / meter | "poziom", "ryzyko", "za dużo", "na czerwono", "w normie" | dial with zones -> needle swings and overshoots to value on the word -> zone lights | `v` 0..1, `zones`, `label`, `set` | S | mid-high: one glance verdict |
| N6 | `cycle` loop | "w kółko", "pętla", "błędne koło", "powtarza się", "cykl" | 3-5 nodes on a ring -> a dot runs the loop, each node lights on its word -> loop keeps running (environment moves, subject settles) | `nodes` [{text, icon, at}], `vicious` (red, speeds up) | S | mid-high: idiom "błędne koło" |
| N7 | `iceberg` | "na pierwszy rzut oka", "pod spodem", "ukryte koszty", "to tylko wierzchołek" | small tip above waterline -> water drops / camera dives on "pod spodem" -> big hidden mass with labels | `top` [labels], `below` [labels], `dive_at` | S | high: classic metaphor, cheap |
| N8 | `funnel` | "z 100 zostaje 3", "odpada", "lejek", "filtr", "tylko nieliczni" | items (icons) pour in -> each layer drops some with a count -> few exit, glowing | `layers` [{label, n}], `icon`, per-layer `at` | M | high: business talk's commonest shape |
| N9 | `balance` scales | "koszt vs zysk", "przeważa", "bilans", "czy warto", "na wadze" | empty scales -> items drop on each pan on their words -> beam tips to the heavier | `left`, `right` [{text, w, at}], `tip_at` | M (prop + affordance) | high: trade-off thoughts |
| N10 | `venn` | "wspólne", "połączenie", "gdzie się spotyka", "ani to, ani to" | two (three) circles slide in -> they overlap on the word -> intersection lights with its label | `sets` [label], `mid` label, `join_at` | S | mid: classic, clear |
| N11 | `matrix2x2` | "szybko i tanio", "pilne i ważne", "dużo / mało", "4 typy ludzi" | axes draw with labels -> dots drop into quadrants -> one quadrant lit | `x`, `y` axis labels, `dots` [{text, q, at}], `lit` | M | mid: strong for frameworks |
| N12 | `pyramid` / foundation | "fundament", "najpierw podstawa", "na szczycie", "hierarchia" | layers stack bottom-up on words -> top piece lands last with a glow (or bottom pulled -> collapse) | `layers` [{text, at}], `collapse_at` | S | mid |
| N13 | `tree` branching | "jeśli ... to ...", "dzieli się na", "przyczyna", "z tego wynika" | root -> branches grow on each "jeśli" -> chosen leaf lit, others dim | `root`, `kids` (2 levels), `pick` | M | mid |
| N14 | `ladder` / staircase | "krok po kroku", "poziom wyżej", "awans", "od zera do" | steps draw up -> a marker (dot/pictogram) hops one step per word -> top flag | `steps` [text], `climb`: [[s, i]] | S | mid |
| N15 | `gap_bridge` | "luka", "przepaść", "jak przejść od A do B", "brakuje mostu" | two cliffs A and B, gap labelled -> planks drop one per word -> marker crosses | `a`, `b`, `gap`, `planks` [{text, at}] | M | mid-high: idiom |
| N16 | `versus` split | "kontra", "A czy B", "my vs oni" | halves slam in from sides, VS badge pops -> winner side glows, loser greys | `a`, `b` (piece specs), `win`, `win_at` | S | mid: refs' split habit; formalises `PAIR_SHAPES` |
| N17 | `lens` magnifier reveal | "przyjrzyjmy się", "drobny druk", "w szczegółach", "pod lupą" | plain layer -> lens glides over it, inside the lens a second layer (the hidden detail) shows -> lens stops on the detail | `base`, `detail` (img or text rows), `path` [[s, x, y]] | M (mask) | high: uses existing magnifying-glass prop |
| N18 | `redact_reveal` | "prawda jest taka", "nikt nie mówi", "ukryte", "sekret" | text with black bars / blur -> bars lift on the word -> key phrase marked | `text`, `hide` [phrases], `lift_at` | S | mid-high: proof-card vibe |
| N19 | `clock` / hourglass / stopwatch | "w 5 minut", "czas ucieka", "codziennie", "za późno", "deadline" | clock lands -> hands sweep (or sand drains) fast on the word -> stop + ring | `type` clock/hourglass/stopwatch, `from`, `to`, `at` | S (prop + affordance) | mid |
| N20 | `calendar` | "30 dni", "co tydzień", "przez rok", "termin", "streak" | month grid -> days cross off / fill on the word (streak) -> one date circled | `days`, `fill`: [[s, n, tone]], `circle` | S | mid |
| N21 | `ranking` race | "na pierwszym miejscu", "wyprzedza", "spadł w rankingu" | sorted bars -> a value changes on the word -> bars swap places (bar-race) | `rows` [{text, v}], `set`: [[s, row, v]] | M | mid: catalogue leaderboard push-in |
| N22 | `distribution` dot pile | "większość", "przeciętny", "wyjątki", "outlier" | dots fall into a histogram -> the bump forms -> one outlier dot lit far away | `bins`, `outlier`, `labels` | M | low-mid |
| N23 | `split_flow` (Sankey-lite) | "gdzie idą pieniądze", "rozkłada się na", "z tego X idzie na" | one band -> splits into widths on each word -> labels with % | `total`, `parts` [{text, v, at}] | L | mid |
| N24 | `route_map` / journey | "droga klienta", "od ... do ...", "po drodze", "przystanki" | abstract map -> dashed route draws, a pin hops stop to stop -> destination flag | `stops` [{text, icon, at}], `shape` | M | mid: catalogue zoom into map marker |
| N25 | `spread` / snowball | "rozchodzi się", "efekt kuli śnieżnej", "viral", "każdy mówi dwóm" | one node -> doubles outward per beat (1, 2, 4, 8 ...) -> count on top | `gens`, `icon`, `count` | S (extends node) | mid-high: idiom |
| N26 | `layers` exploded stack | "pod maską", "z czego się składa", "warstwa po warstwie" | a block -> layers lift apart isometrically, each labelled on its word -> one layer lit | `layers` [{text, at}], `lit` | M | mid |
| N27 | `domino` chain | "jedno pociąga drugie", "lawina", "efekt domina", "reakcja łańcuchowa" | tiles in a row -> first tipped on the word, the chain falls with timing -> last one lit | `tiles` [text], `tip_at`, `step` | S | high: idiom, very readable motion |
| N28 | `bottleneck` | "wąskie gardło", "korek", "nie nadąża", "zatyka się" | many dots flow -> they jam at a narrow neck on the word -> neck widens on the fix word | `in`, `neck` label, `fix_at` | S | mid-high: idiom |
| N29 | `puzzle` | "brakujący element", "pasuje", "układanka", "wszystko się składa" | pieces placed, one hole -> last piece flies in and locks on the word (click burst) | `pieces` [text], `missing`, `lock_at` | S | mid |
| N30 | `receipt` tally | "kosztuje", "rachunek", "płacisz za", "suma", "ukryte opłaty" | receipt prints line by line on the words -> total counts up -> a stamp ("ZA DUŻO") | `items` [{text, v, at}], `total`, `stamp` | S | high for money topics; reuses count + stamp |

Rule carried from Kamil's notes: the subject settles, only the environment keeps moving (prop idle default "none"); every form ends in a held, readable state (NOTES_LOG 50, the drawing is whole).

## 4. Affordances: what each prop can DO (extend `PROP_CAN`)

Today only `barrier` has one (`close` / `open`, its `arm`). Each prop below gets a moving part (`<g class="pp-x">` in `prop_art.mjs`) and acts in `prop_acts.mjs`; `checkActs` then requires the prop to use one on the word.

| Prop | Part | Acts (pose -> pose) | Burst / extra | Trigger words |
|---|---|---|---|---|
| barrier (exists) | arm | close, open | - | stop, blokuje, przepuszcza |
| gavel | head | strike (raise -> hit block) | dust burst + shock lines | wyrok, decyzja, zakazane, koniec dyskusji |
| dice-five | body | roll (tumble, lands on face N) | dots change to N | losowo, ryzyko, przypadek, szczęście |
| magnifying-glass | lens | scan (glide on path), focus (lens grows) | inner layer shows (N17) | sprawdzić, przyjrzeć się, szukać |
| box-open | flaps | open, close; `pop` items out, `drop` items in | items fly from inside | co w środku, pakiet, nic tam nie ma, zamknąć temat |
| brain | lobes | light (one lobe glows), overload (sparks, shake), fade (grey out) | sparks | myśleć, pamiętać, zapomnieć, przeciążenie |
| broom | head | sweep (arc swipe) | chips/dust in its path leave the frame | posprzątać, usunąć, wyczyścić, pozbyć się |
| question | glyph | flip ("?" -> "!") | pop | pytanie -> odpowiedź, okazuje się |
| shield-check | face | deflect (arrows bounce off), crack (fails) | arrow ricochet / crack lines | chroni, bezpieczne, odporne, przebić |
| report | sheet | tick (rows tick one by one), flip page, stamp | stamp lands | raport, sprawdzone, zatwierdzone, audyt |

New props worth drawing with their affordance (same 2D-with-depth look): `hourglass` (drain, flip), `battery` (drain, charge), `target` (hit / miss arrow), `signpost` (two arms point; one lights), `lock` (lock / unlock shackle), `bulb` (on / off), `scale` (tip left / right, N9), `domino tile` (tip), `rocket` (launch), `bin` (drop in, lid closes), `megaphone` (shout waves), `piggy bank` (coin in / crack). Rule: a new prop is accepted only with at least one affordance, so no prop is "a picture that hops".

## 5. Selector: shape of thought -> 3+ candidate forms

Use: classify the thought (existing `SHAPES` + new ones marked *new*), pick the first candidate not used yet in this short; the verb (S1) picks the beat. Gate proposal for `scene_map.py`: **a main form at most once per short** (today only two consecutive thoughts with the same shape + kind are refused), and at least 2 thoughts per short from the "picture" groups (metaphor / iconographic), not only templates.

| Shape of thought | PL cue | Candidates (existing in plain, new in bold) |
|---|---|---|
| quantity (how many) | "X ludzi", "tysiące" | `big`, `stat`, `grid`, **isotype**, **receipt** |
| part of whole *new* | "co trzeci", "połowa", "%" | `grid`, **isotype**, donut (later, not in the 30), `bars` |
| trend / change *new* | "rośnie", "spada" | **trend**, `bars` v -> b, **gauge**, **kinetic_word** (grow/fall) |
| scale / ratio *new* | "10 razy", "kropla w morzu" | **isotype**, `bars`, scale_zoom (later: `prop` sizes + camera zoom-out), `big` |
| sequence / how | "najpierw, potem" | `flow`, `steps`, **ladder**, **route_map**, comic panels (later, M) |
| cause -> effect *new* | "przez to", "pociąga" | **domino**, `flow` with fail, **tree**, **spread** |
| cycle *new* | "w kółko", "błędne koło" | **cycle**, `flow` looped, `node` ring |
| hierarchy / foundation *new* | "fundament", "szczyt" | **pyramid**, **layers**, **tree** |
| hidden / reveal *new* | "pod spodem", "nikt nie mówi" | **iceberg**, **redact_reveal**, **lens**, `box-open` pop |
| filter / selection *new* | "odpada", "tylko nieliczni" | **funnel**, **bottleneck**, `table` rows dim, **isotype** fall-out |
| trade-off *new* | "koszt vs zysk", "czy warto" | **balance**, **matrix2x2**, **versus**, `bars` pair |
| overlap *new* | "wspólne", "połączenie" | **venn**, `node` graph, **puzzle** |
| gap / journey *new* | "luka", "od A do B" | **gap_bridge**, **route_map**, **ladder** |
| time pressure *new* | "czas ucieka", "30 dni" | **clock**, **calendar**, `timeline` now-line |
| level / risk *new* | "ryzyko", "za dużo" | **gauge**, `bar`, **kinetic_word** (shake), shield `crack` |
| spread / growth *new* | "rozchodzi się", "kula śnieżna" | **spread**, **trend**, `node` |
| block / protect *new* | "blokuje", "chroni" | barrier `close`, shield `deflect`, lock, **bottleneck** |
| compare (existing) | "A ma, B nie ma" | `bars`, `table`, `quiz`, **versus**, **before_after** |
| contrast (existing) | "nie X, tylko Y" | **before_after**, **versus**, `say` strike, `chip` pair |
| choice (existing) | "co wybierasz" | `quiz`, `toggle`, `fan`, signpost prop |
| list (existing) | "3 rzeczy" | `steps`, `fan`, `list` card, **puzzle**, `check` |
| relation (existing) | "łączy", "zależy od" | `node`, **venn**, **tree** |
| time (existing) | "kiedy", "przez rok" | `timeline`, **calendar**, **clock** |
| proof / thing (existing) | "tu jest dowód" | `panel` crop, `web`, `post`, `chat`, `file`, **redact_reveal**, **lens** |
| title / maxim (existing) | the thesis | `head`, `maxim`, `say`, **kinetic_word** |

## 6. Order (value / effort)

1. **Prop affordances for the 9 existing props** (S each; the mechanism exists in `PROP_CAN` / `partTrack`).
2. **kinetic_word** (S) 3. **isotype** (S, extends `grid`) 4. **trend** (S) 5. **before_after** (S) 6. **iceberg** (S) 7. **domino** (S) 8. **gauge** (S) 9. **cycle** (S) 10. **funnel** (M) 11. **balance** (M) 12. **receipt**, **venn**, **bottleneck**, **redact_reveal**, **clock** (S), then M/L.
Selector gate (`scene_map.py`: new shapes, form once per short) goes in with the first 5 forms, as `warn` first (proportionality: block only after an incident).

Test per new form (house rule "test alternatives for real"): one clip of our own sentence on localhost, side by side with the template it replaces, Kamil picks.

## Sources

- FT Visual Vocabulary: https://github.com/Financial-Times/chart-doctor/blob/main/visual-vocabulary/README.md ; https://data.europa.eu/apps/data-visualisation-guide/visual-vocabulary ; https://royal-statistical-society.github.io/datavisguide/docs/choosing.html
- Data Visualisation Catalogue (about 60 types by function): https://data.europa.eu/apps/data-visualisation-guide/dataviz-catalogue
- Isotype: https://en.wikipedia.org/wiki/Isotype_(picture_language) ; https://plato.stanford.edu/entries/neurath/visual-education.html ; animated vs static Isotype thesis: https://phaidra.fhstp.ac.at/api/object/o:4335/download
- Dan Roam, six ways of seeing: https://www.mindtools.com/?p=58150 ; https://everypageispageone.com/2011/12/18/book-review-back-of-the-napkin/
- Animated infographic forms (motion video, loop, interactive; sequential reveals): https://learn.g2.com/animated-infographics ; https://blog.nobledesktop.com/tips-for-creating-effective-animated-infographics
- Internal: `~/Dane/ref-catalog/2026-12-05/report.json` (120 shorts), `docs/designs/2026-12-05-ref-motion-catalog.md`, `style/REF-shorts-*.md`, NOTES_LOG 50 / 115.
