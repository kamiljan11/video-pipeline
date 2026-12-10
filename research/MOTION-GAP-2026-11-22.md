# MOTION-GAP: czego brakuje naszym filmom wobec "super edytowanych" + czy jest system-matka (2026-11-22)

Host: laptop. Metoda: GitHub REST (gwiazdki, licencja, `pushed_at`, ostatnie wydanie, czytane 2026-11-22), WebSearch, pliki repo. Nic nie instalowane, nic nie wgrywane do chmury.
Status: UNVERIFIED tam gdzie `[NIEPEWNE]`. Ceny z blogów dostawców = orientacyjne, nie z cenników. Nie wyszukiwałem: Captions/Mirage, Riverside Magic Clips, Adobe Premiere AI, LordIcon, Fluent Emoji (nic o nich poniżej nie twierdzę).

## 0. Najuczciwszy wniosek najpierw

1. **Silnik scen NIE jest wąskim gardłem.** Zamiana na Remotion/Motion Canvas nie naprawi skarg #45-#64 (rysunki małe, chaos, "tylko tekst"): to są błędy układu i doboru treści (kto czyta co i w jakiej kolejności), a każdy z tych silników zostawia układ ręcznie autorowi (x/y albo flexbox w kodzie). Mamy to samo: HTML/CSS w Chrome. Dowód: NOTES_LOG.md wiersz 64 ("elementy porozrzucane bez kolejności czytania, pieczątka na strzałkach, strzałki krzyżują się"), scene_lib.mjs nagłówek (pozycje `x, y`, kamera mierzy rozmiary po fakcie).
2. **Rysunki w ogóle mogą być złym pomysłem dla podcastu.** Obejrzane klatki 9 kanałów: ciało odcinka bez grafik w 9/9, B-roll/karty tylko w pierwszych minutach, rytm ciała 3,7-7,3 cięć/min (research/podcast/VISUAL-LONG.md: VL1, VL3, VL6). To samo wniosek Kamila z wiersza 63. "Filmiki robione przez AI, które widzi w necie" to w dużej mierze shorty/solo explainery, nie podcasty.
3. **Nie ma jednego gotowego systemu, który zastąpi lub zaudytuje nasz** (sekcja 6). Są kawałki do podpięcia.

## 1. Narzędzia: istnieją? licencja? aktywne?

| Narzędzie | Stan (źródło) | Licencja | Pasuje do nas? |
|---|---|---|---|
| Remotion | v4.0.545, 2026-11-18, 74,9k gwiazdek (https://github.com/remotion-dev/remotion) | własna, nie OSS: bezpłatna dla osoby i zespołu do 3 osób, firmy 4+ płatna, "w Remotion 5.0 licencja się nieco zmieni" (https://www.remotion.dev/docs/license/faq) | Tylko React, przepisanie kart. Kamil solo = bezpłatnie dziś, ryzyko po zmianie 5.0. [Wiersz ADR-0003: już odrzucone] |
| Motion Canvas | v3.17.2 z 2024-12-14, ostatni push 2026-07-02, MIT (https://github.com/motion-canvas/motion-canvas) | MIT | Brak headless renderu w rdzeniu (źródło: https://www.pkgpulse.com/guides/remotion-vs-motion-canvas-vs-revideo-programmatic-video-2026). Bez przewagi nad Chrome+seek. |
| Revideo | repo `redotvideo/revideo` zwraca 301/404; README pod `midrender/revideo`, raportowane zrośnięcie z edytorem Midrender [NIEPEWNE, brak komunikatu pierwotnego] (https://raw.githubusercontent.com/midrender/revideo/main/README.md) | MIT (wg pkgpulse) | Fork Motion Canvas z headless; roadmapa pod produkt komercyjny. Nie warto. |
| Manim CE | v0.22.1, 2026-10-27, 42,8k gwiazdek (https://github.com/ManimCommunity/manim) | MIT | Python, ładny dla matematyki/wykresów; UI-podobnych scen (okno, chat) nie robi. Dobry tylko jako dodatek do wykresów/krzywych [własna ocena, nie testowane]. |
| Lottie (lottie-web) | MIT, ostatni push 2025-09-01 (https://github.com/airbnb/lottie-web); dotlottie-web MIT, 2026-11-21 (https://github.com/LottieFiles/dotlottie-web) | MIT (kod); animacje: Lottie Simple License, ale strona docs mówi o CC per animacja, więc sprawdzać każdą (https://help.lottiefiles.com/animation-licensing-basics-) | Tak: ikony/emotki w scenach. Seek klatek wspierany (goToAndStop) [z wiedzy, nie testowane]. |
| Rive | rive-wasm 2.54.0, 2026-11-21, MIT (https://github.com/rive-app/rive-wasm) | MIT (runtime) | Wymaga plików .riv z edytora Rive (GUI), słabo dla agenta. Pomijać. |
| rough.js / rough-notation | rough v3.1.0 z 2019, push 2024-07 (https://github.com/rough-stuff/rough); rough-notation push 2024-03 (https://github.com/rough-stuff/rough-notation) | MIT | **Już mamy mechanikę** (`gfx/rough_lib.mjs:2`). Nic do dokupienia. |
| Excalidraw | v0.18.1, push 2026-11-22, MIT (https://github.com/excalidraw/excalidraw) | MIT | Styl "szkic" i biblioteki kształtów, ale to edytor, nie animator. [Pomysł: eksport SVG kształtów do `rough_lib`.] |
| GSAP | od 2025-04-30 licencja "no charge", wszystkie wtyczki (SplitText, DrawSVG, MorphSVG) za darmo (https://webflow.com/blog/gsap-becomes-free, https://gsap.com/community/standard-license/) | Standard (nie OSS) | **Już mamy** (ADR-0003, `gsap@3.15.0`, tylko karta `count`). Można rozszerzyć na SplitText (litery/słowa) i DrawSVG (rysowanie linii) w scenach. |
| Theatre.js | Apache-2.0, ostatni push 2024-08-14 (https://github.com/theatre-js/theatre) | Apache-2.0 | Edytor GUI osi czasu; martwy od 2 lat. Pomijać. |
| HyperFrames (HeyGen) | v0.9.83, 2026-11-22, 88k gwiazdek, Apache-2.0 (https://github.com/heygen-com/hyperframes) | Apache-2.0 | Ta sama architektura co nasza (HTML+GSAP -> MP4); ma `layoutAudit` i "motion doctrine" (research/REPO-SURVEY-2026-11-22.md §1.4). Pożyczyć audyt układu, nie zmieniać renderera. |
| Napisy kinetyczne (Submagic/CapCut) | Zamknięte, chmura. Otwarty odpowiednik: ASS z `\t()` w FFmpeg/libass | n/d | **Mamy** `caption_pop` 60->108->100 % w 130 ms (`build_edl.py:574`, `tests/test_caption_style.py:58`). Brak: kolor aktywnego słowa i emfaza słów kluczowych [NIEPEWNE: nie sprawdziłem pełnych stylów ASS]. |
| Stock wideo | Pexels: bez atrybucji, API nie do trenowania modeli (https://help.pexels.com/hc/pt-br/articles/900005880463); Pixabay: komercyjnie OK, bez atrybucji (https://pixabay.com/id/service/license, strona z 2019, sprawdzić aktualną) | własne | **Mamy** `stock.py` (Pexels, 200 zapytań/h). |
| Dźwięk (whoosh/riser) | Freesound API: tylko niekomercyjnie bez umowy (https://freesound.org/docs/api/terms_of_use.html); Mixkit: licencja per element, część ograniczona (https://mixkit.co/terms/) | CC / własne | Żadne źródło "wciągnij i zapomnij" dla komercji. Bezpieczniej: **generować własne** syntezą (mamy `music/gen_music.py`, `make_beds.py`). |

## 2. Analiza luk (czego mają, a my nie)

| # | Luka | Dowód u nich | Dowód u nas | Waga |
|---|---|---|---|---|
| G1 | **Układ automatyczny (kolejność czytania, siatka, odstępy)** | HyperFrames ma `layoutAudit` (research/REPO-SURVEY-2026-11-22.md §1.4); arjay: "element 70-80 % panelu, 1-3 naraz" (style/REF-shorts-arjay.md pkt 3-4) | Ręczne `x,y` w specu; skargi #45, #46, #64; `gfx/scene_check.mjs` istnieje, ale wiersz 64 mówi "do zrobienia przed następnym filmem solo" | WYSOKA |
| G2 | **Dźwięk na każdej grafice i element po elemencie** (whoosh, pop, tick, riser do puenty) | W shortach referencyjnych whoosh na starcie karty -13,9 dB (style/REF-shorts-proof-cards.md:36) | Whoosh tylko na typach kart `chap, slide, web, scene` (`gfx_types.py:9`), nie na elementach wewnątrz sceny; meme celowo bez [NIEPEWNE: nie sprawdziłem czy `sfx` w scenach dostaje punkt na element] | WYSOKA (tania) |
| G3 | **Biblioteka ikon/ilustracji** (zamiast prostokątów i tekstu: "tylko tekst, nie wizualizacja", #59) | arjay: ludzie z imionami i kolorami, kursory, ikony (REF-shorts-arjay.md pkt 1, 6) | `KINDS` w scene_lib.mjs: `win, file, term, chip, node, chat, you, …` bez ikon; `gfx/toons/` ma 1 SVG (`cat_typing.svg`) | WYSOKA |
| G4 | **Easing i przejścia spójne** (spring/overshoot, stagger, mask-reveal) | HyperFrames "motion doctrine"; GSAP SplitText/DrawSVG | `motion_tokens.mjs` już ma EASE/F/STAGGER, ale `MOTION.legacy` zostaje domyślne ("cards without motion draw byte for byte as before", scene_lib.mjs) | ŚREDNIA |
| G5 | **Kinetyczne napisy kluczowych słów (duży tekst na pustej połowie kadru)** | DOAC A: ~9 z 36 klatek kinetic text, pusta strona kadru (VISUAL-LONG.md VL10); tylko cold open | `caption_pop` jest; kinetic keyword text jako osobna warstwa: `kw` w gramatyce [NIEPEWNE co dokładnie] | ŚREDNIA |
| G6 | **Gęstszy cold open** (2-3x cięć niż ciało) | DOAC 20,3 vs 6,0 cięć/min; Imponderabilia 15,0 vs 5,7 (VISUAL-LONG.md VL2) | Nie sprawdzone w naszym planie podcastu [NIEPEWNE] | ŚREDNIA |
| G7 | **B-roll** | Tylko w cold open (VL6) | `stock.py`, `broll.py` są; bramka C11 w `critic.py` | NISKA |
| G8 | **Ruch kamery** | DOAC powolne najazdy 1-1,4 %/s (VL13); reszta statyczna (VL4) | Mamy `single_drift` (NOTES_LOG #61) i `word_punches` (#62) | zrobione |
| G9 | **Audyt wzrokowy gotowych klatek** (pęknięty układ, ucięty tekst, nakładanie) | wideo-use: filmstrip + waveform `timeline_view` (REPO-SURVEY §1.2) | `film_check.py` (1454 linii), `scene_check.mjs`, `stills.py`, `viewer_pack.py`; nie widzę automatycznego przeglądu wizualnego przez model wzrokowy [NIEPEWNE] | WYSOKA |

## 3. Rekomendacja: top 3 (wpływ/wysiłek)

| # | Zmiana | Wysiłek | Wpływ | Uzasadnienie |
|---|---|---|---|---|
| 1 | **Automatyczny układ + audyt układu scen** (kolejność czytania L->P/G->D, siatka, minimalny rozmiar elementu >= 70 % strefy, zakaz przecinania strzałek, pieczątka nie na strzałce), odmowa renderu przy złym układzie | 1-2 dni (rozszerzyć `scene_check.mjs`, pożyczyć koncepcję `layoutAudit` HyperFrames, Apache-2.0) | Największy: usuwa #45, #46, #64 u źródła | Skargi Kamila to układ, nie silnik. |
| 2 | **Dźwięk na każdy element sceny** (własne whoosh/pop/tick generowane syntezą; ducking już jest `sfx_duck`) + przegląd zasady "każda grafika = dźwięk" | pół dnia | Wysoki, tani; "profesjonalność" na słuch | G2; licencje Freesound/Mixkit niepewne, więc własna synteza. |
| 3 | **Ikony/ilustracje w scenach**: nowy kind `icon` (Lottie JSON z `dotlottie-web`/lottie-web, seek po klatkach, tylko animacje o zweryfikowanej licencji CC0/Simple) + własny zestaw SVG; rozszerzyć GSAP o DrawSVG/SplitText | 2-3 dni | Wysoki dla shortów i solo longów; **dla podcastu ma sens tylko oszczędnie** (VL1) | G3 |

**Zamiana silnika: NIE.** Augmentacja: tak (Lottie na ikony, GSAP SplitText/DrawSVG na litery i linie; rough.js już zbędne). Remotion/Motion Canvas/Revideo: koszt przepisania całego `scene_lib.mjs` (1210 linii) + 33 testów gfx, zero rozwiązania układu. Jeśli po #1-#3 film nadal wygląda "gorzej niż w necie", przyczyną będzie treść/rytm (decyzje montażowe, nie biblioteka); to też wniosek z VISUAL-LONG (VL3: cięcia za mówcą).

## 4. System-matka: edytory AI (a), co automatyzują, czy agent może sterować, prywatność

Wszystko poniżej to **chmura = trzeba wgrać nagranie Kamila** (flaga prywatności; nagranie podcastu z gościem = dane osoby trzeciej).

| Narzędzie | Automatyzuje | API/agent | Cena (orient., źródło sprzedawcy) | Uwaga |
|---|---|---|---|---|
| Descript | edycja po transkrypcie, usuwanie fillerów, agent Underlord | **API + serwer MCP** (https://api.descript.com/v2/mcp, OAuth; https://help.descript.com/api-and-mcp/api; https://descript.com/mcp); zużywa minuty mediów i kredyty AI; opis API "early access" w jednym źródle [NIEPEWNE] | od 0 do 65 USD/m (listicle) | Najbliżej "agent steruje edytorem", ale polski i podcast 2 osób: nie zweryfikowane |
| Opus Clip | wybór klipów z długiego, napisy, hook | API na planach Pro (Beta)/Max/Business, 30 req/min (https://www.opus.pro/blog/best-video-clipping-apis); konkurent pisze "closed beta" [sprzeczne] | Pro ~29, Business z API ~69 USD/m (listicle) | Tylko shorty z długiego |
| Submagic | napisy kinetyczne, Magic Clips | API żywe wg własnego bloga (https://www.submagic.co/blog/does-opus-clip-have-an-api); metered 0,10-0,15 USD/min na Business+API 69 USD (wtórne) | patrz wyżej | Polski i styl napisów: nie zweryfikowane |
| CapCut | wszystko ręcznie/szablony | brak publicznego API w wynikach | n/d | Nie nadaje się dla agenta |
| Gling | cięcie ciszy/fillerów | brak API w wynikach | ~20 USD/m (vendor-listicle) | Mamy własne (`cuts.py`, `edges.py`, `build_edl.py`) |
| AutoPod | przełączanie kamer wg mówcy w Premiere | brak API w wynikach | ~29 USD/m (jedno źródło) | Pluginy do Premiere, nie Linux |
| Captions/Mirage, Riverside Magic Clips, Adobe Premiere AI | [NIEPEWNE: nie wyszukane] | | | |

Wniosek (a): **żaden nie zastępuje naszego potoku** (brak sterowania po agencie dla większości, wymóg wgrania nagrania, subskrypcja płatna: sprzeczna z zasadą Kamila "infrastruktura na subskrypcji/lokalnie"). Descript+MCP to jedyne, co agent da radę prowadzić; używać jako **eksperyment na materiale publicznym**, nie jako rdzeń.

## 5. Systemy OSS (b)

| Projekt | Stan | Licencja | Werdykt |
|---|---|---|---|
| auto-editor | 6,06k gwiazdek, push 2026-11-22 (https://github.com/WyattBlue/auto-editor) | Unlicense | Cięcie ciszy; mamy własne, nie dokładać |
| browser-use/video-use | 31,4k, push 2026-10-08 (https://github.com/browser-use/video-use) | MIT | Pętla agentowa + self-eval przy każdym cięciu; wymaga ElevenLabs (płatne); pożyczyć pomysł (REPO-SURVEY §1.2) |
| HyperFrames | patrz tab. 1 | Apache-2.0 | `layoutAudit` |
| OpenMontage | 82,4k, push 2026-11-16 (https://github.com/OpenMontageInc/OpenMontage) | **AGPL-3.0** | Tylko pomysły, nie kopiować kodu do repo MIT |
| MoneyPrinterTurbo | 145k, push 2026-11-22 (https://github.com/harry0703/MoneyPrinterTurbo) | MIT | Generator stock+TTS+napisy; nie mówca-człowiek; [NIEPEWNE: kod nieprzeczytany] |
| MoneyPrinterV2 | 32,5k (https://github.com/FujiwaraChoki/MoneyPrinterV2) | AGPL-3.0 | Pomijać |
| ShortGPT | 8,2k, ostatni push 2025-02-10 (https://github.com/RayVentura/ShortGPT) | MIT | Martwy |
| LosslessCut | 46,3k (https://github.com/mifi/lossless-cut) | GPL-2.0 | GUI do cięć; zbędne |

Gwiazdki generatorów "AI wideo z ChatGPT" mówią o popularności, nie o jakości montażu mówcy; z całego zestawu żaden nie ma bramek jakości jak nasze (`film_check.py`, `critic.py`, `av_check.py`).

## 6. Automatyczne QA gotowego wideo (c): co mamy, czego brak

| Obszar | Mamy (plik) | Brak / do dodania |
|---|---|---|
| Synchronizacja A/V | `av_check.py` (dziury w pakietach audio, długość, 12 punktów vs ref), `sync_check.py` (karty/napisy vs EDL, 80 ms), `lip_check.py` (NOTES #40) | nic krytycznego |
| Głośność | `critic.py` C7 (-14 LUFS, TP -1), `master_audio.py` | REPO-SURVEY §3.1: pomiar miksu końcowego był dziurą [sprawdzić czy domknięta] |
| Dokładność napisów | `critic.py` C8 (ponowna transkrypcja vs kept transcript), `words_check.py` | ok |
| Spójność kolorów | `color_ref.py` (ściana stała mimo auto-ekspozycji telefonu) | ok |
| Cięcia: ciche/głośne krawędzie | `critic.py` C12, C13, `edges.py` | ok |
| Zamrożenie/podwojenie klatek | `dejudder.py` (commit 15e801a/"doubled = a freeze mid-motion only") | ok |
| Układ scen i nakładanie | `gfx/scene_check.mjs` (DOM) | wzmocnić (#1 wyżej) |
| **Przegląd wzrokowy klatek vs brief przez model** | `stills.py`, `viewer_pack.py` robią materiał | automatyczny przegląd model-wzrokowy: nie widzę; rubryka (ucięta twarz/tekst, nakładanie, mały rysunek, chaos) odpalana subagentem **na subskrypcji**, zrzuty tylko lokalne [NIEPEWNE: nie czytałem `content_review.py`] |
| Mruganie/błyski (fotoczułość, Harding) | nie znalazłem | ffmpeg `signalstats` + próg 3 błyski/s; mały skrypt |
| VMAF/SSIM | brak | **Niski pożytek**: wymaga referencji; kodujemy raz z mastera (VMAF = pełna referencja, https://github.com/Netflix/vmaf; licencja w API "NOASSERTION", sprawdzić plik LICENSE [NIEPEWNE]) |
| Narzędzia zewnętrzne | `vidqa-cli` (PyPI; ffmpeg+OpenCV+lokalny Ollama; freeze/drop/silence/clipping/text; https://pypi.org/project/vidqa-cli/) | [NIEPEWNE: autor, licencja, gwiazdki nieznane; nie instalować bez weryfikacji, zasada "instalacja = weryfikacja bezpieczeństwa"]. Badania: VLM sędzia nie bije VMAF, bije metryki klatkowe (wyniki wyszukiwania, arXiv: https://arxiv.org/html/2510.08789v2 "Q-Router", agentowe VQA) |

**Czy jest jeden system, który zaudytuje to, czego Kamil nie widzi?** Nie. Nasz zestaw bramek jest szerszy niż cokolwiek znalezione. Najbardziej wartościowy brakujący element = wzrokowy przegląd klatek i wykrywanie błysków; reszta już istnieje.

## 7. Co dalej (kolejność)

1. Układ scen + audyt (G1). 2. Dźwięk na element (G2). 3. Ikony `icon` + GSAP SplitText/DrawSVG (G3, G4). 4. Skrypt błysków i rubryka wzrokowa jako bramka film_check. 5. Decyzja Kamila: czy podcast ma w ciele grafiki w ogóle (dowód: VL1 9/9 bez grafik).

Status: VERIFIED = metadane GitHub z 2026-11-22 i cytaty plik:linia. UNVERIFIED = ceny/API dostawców (listicle), wszystko z `[NIEPEWNE]`, brak testu uruchomieniowego jakiegokolwiek narzędzia.
