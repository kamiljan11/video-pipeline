# Słownik (video-pipeline)

Pełny słownik planu i EDL: repo panelu, `docs/GLOSSARY.md`. Tu terminy z montażu zespołowego (ADR-0011) i kart.

| Termin | Znaczenie |
|---|---|
| karta (grafiki) | jedna grafika na ekranie, wpis w `gfx_specs.json` renderowany do `gfx/<id>.mov` (`chap`, `kw`, `slide`, `web`, `scene`, `float`, `lower`, `end` …) |
| karta roli | plik `team/roles/<rola>.md`: misja, wejście, wyjście, kiedy etap skończony. Nie mylić z kartą grafiki |
| scena (`scene`) | karta-schemat: elementy (`k`) na płótnie 2560x1440 i kamera, która je kadruje (ADR-0010) |
| element (piece, `k`) | jedna rzecz w scenie: okno, terminal, węzeł, napis `say` … (lista: README › Scena) |
| przystanek kamery (`cam`) | `{t, on}`: co kamera kadruje w chwili `t` |
| rozdział / `chap` | część filmu z `story.json`; karta `chap` otwiera ją na ekranie (do 3 s od pierwszego słowa części) |
| okno źródła (`source_windows`, `srcwin`) | cytowana strona nagrana na żywo w okienku obok kółka PiP z mówcą, fakt zaznaczony markerem (`source_window.py`, ADR-0051) |
| znacznik (`marks[]`) | tekst ze strony, który okno źródła zaznacza w chwili słowa `word`; nie znaleziony = nagranie nieudane |
| bramka | sprawdzenie, które zatrzymuje render z nazwą: `edl_guard`, `scene_check`, `film_check` |
| gotowość (readiness) | `readiness.py`: każda uwaga Kamila i lekcja z refów to pozycja; **done** = bramka w kodzie, uzbrojona i uruchamiana przez `run_short.sh`; **deferred** = bramka przyjdzie z formą fazy B/C; **skipped** = odrzucona z powodem (ADR-0040, `docs/PRODUCTION-READINESS.md`) |
| fazy A-D | dyrektywa Kamila 2026-12-05 (`docs/DIRECTION.md`): A gotowość bramek, B porównanie z refami, C paleta form, D pełna produkcja shortów |
| lista kontrolna (checklist) | `style/checklist.json`: co każdy long, short i folder `out/` musi mieć; `skip` w planie = pominięcie z powodem |
| paleta (muzyki) | `music_palette {name, key}`: inny utwór na każdy film; rejestr w `render/music_ledger.json` |
| behind | karta za postacią: tekst między tłem a mówiącym (`behind.py`, ADR-0005) |
| cover | część karty `behind` zasłonięta przez mówiącego (0–1, `gfx/<id>.cover.json`); `film_check` przepuszcza najwyżej 0,15 |
| face_full | udział czasu longa, w którym na twarzy nie ma niczego z EDL (karta, float, sticker, scena, lower, chap, end, b-roll); `film_check` long.face_full <= 0,35 (autor kursu CCC, n=1, do rewizji po szerszym badaniu); liczy każdy overlay, więc jest niższy niż pomiar detektorem twarzy na renderze (twarz widać też w PiP, obok kart kw i stickerów) |
| faza (`phase`) | punkt `style/checklist.json` sprawdzany osobnym wywołaniem `film_check.py --phase <nazwa>` (`behind`: po `behind.py`) |
| short / rolka | film 9:16 z fragmentu longa (`plan_<id>.json`, `"vertical": true`); „rolka” = to samo na Instagramie |
| fragment testowy (`fragment.py`, `FRAGMENT.json`) | okno słów longa (keeps w kolejności odtwarzania) wycięte z `plan_long.json` do nowego work dir, żeby sprawdzić pipeline longa na ~3 min przed renderem całego (long-lite faza 7); != fragment longa na short |
| karuzela (Instagram) | post z 5-10 slajdów 1080x1350 (`out/instagram/<post>/slide_NN.png` + `caption.json` z `alt[]`), sprawdza `ig_check.py`; slajdy z `carousel.json` (hak, 3-8 myśli, wezwanie), renderuje `ig_carousel.py` + `gfx/carousel_gfx.mjs` |
| Reel | short wrzucony na Instagram; podpis w `out/instagram/reels/<short>.json`, link „w bio”, bo w podpisie nie jest klikalny |
| kandydat (`clips.json`, `posts.json`) | fragment albo post oceniony w rubryce 0-3; `"make": true` = musi być w `out/` |
| pakiet | `out/youtube/*.md` (tytuły A/B/C, opis, rozdziały, tagi), `out/thumbnails/`, `out/posts/` |
| mem (`meme`) | karta ze znanym memem (szablon z `style/memes.json`, obraz w `render/memes/`, ADR-0008) i naszym tekstem w jego polach; 9:16: `split` / `full` / `corner`, 16:9: obraz na lewo od PiP |
| naklejka (`sticker`) | 16:9: wycięta postać albo twarz z mema obok mówiącego, w wolnym polu po prawej (`render.mjs` STICKER_BOX); nie osobny ekran, bez PiP (Kamil 2026-11-05: „memy wycinać i wklejać dookoła mnie”) |
| układ `side` | 16:9: scena do 5 elementów rysowana obok mówiącego (`scene_lib.mjs` SIDE), on zostaje na pełnym kadrze; `screen_grammar.py` nadaje go sam |
| osobny ekran | karta, która zasłania mówiącego (`gfx_types.is_full`); `film_check` liczy ich częstotliwość, udział czasu i przerwy między nimi |
| układ `corner` | 9:16: grafika na cały ekran, Kamil w kółku w prawym dolnym rogu (`gfx_types.CORNER`) |
| PiP | 16:9: twarz w okienku w rogu nad pełnoekranową kartą (`slide`, `web`, `scene`, `meme`; `assemble.py`). Okienko wycinane jest z nagrania wokół głowy danego fragmentu (`gfx_types.pip_window`: głowa = 62% wysokości okienka, nad nią 12% zapasu), a nie z przybliżonego obrazu (Kamil 2026-11-05: „scentruj”); tylko z kluczem planu `"head_track": true` (stare EDL-e bez klucza renderują się jak dawniej), `film_check` wymaga go przy oknach z twarzą |
| grafika posta | `grafika.png` posta LinkedIn (`gfx/post_gfx.mjs`): sama niesie przekaz, bez tekstu posta; `post_check.py` sprawdza OCR-em, czy widać jej słowa, i kontrast WCAG |
| punch-in | szybki najazd kamery na twarz na ważnym słowie (`emph` w planie); pod kartą z twarzą w boksie/kółku/PiP go nie ma |
| `punch_headroom` | ile nad twarzą zoom musi zostawić: `"hair"` cała głowa, `"face"` czoło-broda (ADR-0012) |
| ogon (`tail`) | sekundy obrazu po ostatnim słowie (plan/EDL `tail`, ffmpeg tpad/apad); w shorcie <= 0,6 s i bez karty `end` (bramka `short.end`, ADR-0014) |
| `gfx_lead` | o ile sekund grafika wchodzi przed swoim słowem (klucz planu, -0,5..-0,1 s; ADR-0015) |
| głos (`style/voice.md`) | jak Kamil pisze, z jego tekstów; lista `## Zakazane` blokuje posty i artykuły |
| artykuł | wpis na blog kamiljan.com z filmu (`out/blog/<slug>/article.json`, `article_check.py`); wchodzi PR-em `publish_post.py`, merge = Kamil |
| hook | pierwsze słowa shorta, na ekranie od 0 s (`hook_text` planu); z `clips.json` `hook` |
| zabójcy hooka | 6 błędów, które `hook_check.py` odrzuca: powitanie, tytuł-lista, rozbieg, mglista obietnica, brak stawki, brak tekstu w 1. klatce (ADR-0016) |
| bank hooków | `style/hook_bank.json`: sprawdzone hooki (`own-*`) i mechanizmy (`mech-*`); `result` = wyświetlenia / mediana kanału, null do pomiaru |
| `hook_from` | id wiersza banku, od którego wyszedł hook shorta (`clips.json`) |
| wariant hooka | jeden z >= 3 hooków kandydata w `clips.json` `hooks`; wybrany = `hook` |
| still (stopklatka karty) | jedna klatka karty graficznej, gdy wszystko już weszło (`still` w specu albo ostatnie wejście + 0,6 s), na prawdziwej klatce filmu, ze zdaniem mówionym pod nią (`stills.py`) |
| akceptacja stilla | klucz renderu karty w `gfx/stills/accepted.json` (`stills.py accept`); od pierwszego arkusza bez niej `render.mjs` nie robi `.mov` (ADR-0018) |
| zaakceptowany wygląd (`accepted.py`) | INNE niż akceptacja stilla: reguły pętli shortów z poprawek Kamila (każda z numerem wiersza style/NOTES_LOG.md), sprawdzane na plan/edl/napisach przed renderem przez `run_short.sh`; zmiana reguły tylko z nowym wierszem i słowami Kamila |
| tokeny ruchu | czasy ruchu kart w klatkach przy 30 fps, 4 krzywe (land, pop, shift, leave), 5 staggerów; `gfx/motion_tokens.mjs` (ADR-0017) |
| `"motion": "tokens"` | klucz karty sceny: czasy z tokenów; bez klucza = `legacy`, czasy sprzed tokenów (gotowe filmy bez zmian) |
| stagger | odstęp wejścia kolejnych elementów grupy (wiersze, linie terminala, wiadomości), w klatkach; max 12 |
| `{{LONG_URL}}` | znacznik w opisie shorta w miejscu linku do longa; po publikacji longa `python3 desc_check.py --fill-long <url> out` wstawia prawdziwy link (desc_check daje WARN, dopóki znacznik jest) |
| `publish_day` | dzień publikacji posta w `posts.json`, liczony od premiery longa (0 = dzień premiery); jeden post dziennie |
| `cta_variant` | forma zamknięcia posta LinkedIn: `question` (ostatnia linia = pytanie) albo `ps` („P.S. …?”); zapisana w `linkedin.json`, do przeglądu ADR-0015 (do czasu `results.jsonl` przegląd czyta ją z `out/posts/*/linkedin.json`) |
| end screen | elementy YouTube Studio (film, playlista, subskrypcja) w ostatnich 5-20 s longa; `## End screen` w long.md mówi, na co wskazują |
| `first_comment` | tekst pierwszego komentarza pod postem LinkedIn (`linkedin.json`); tam idą linki ponad jeden w treści (dziś wklejany ręcznie, kod go nie sprawdza) |
| rejestr badań (ledger researchu) | `creator-study/round2/ledger.jsonl`: jedna reguła z badań = jeden wpis z `id`, `form`, `status` (`todo`/`done`/`merged`/`deferred`/`rejected`) i `ref`; nie mylić z rejestrem muzyki `render/music_ledger.json` (ADR-0019) |
| `done` vs OK w filmie | `done` w rejestrze = jest kod i punkt `film_check` (`check:<id>`); OK w filmie = ten punkt przeszedł w raporcie danego filmu (`research_gate --report`); render wymaga obu |
| `read_along` | zaznaczenie linii cytatu (terminal, okno, plik) w chwili, gdy Kamil ją czyta (L16b); w planie indeksy słów |
| `roadmap` / `part_tag` | `chap_style` karty `chap` (L9): `roadmap` = cała mapa części (zrobione / bieżąca / następne), `part_tag` = mała plakietka części w lewym górnym rogu, mówca zostaje |
| definicja (`define`) | karta `lower` z `define: true` (L12): termin w kolorze akcentu i definicja do 20 słów |
| `note` | mała karta z ikoną lucide i jednym zdaniem (L21), np. „Link do repozytorium w opisie” |
| nie kandydat (`odd_face`) | klatka, której `frame_pick.py` w ogóle nie bierze na miniaturę ani okładkę: wzrok w bok, w dół lub w górę, przymknięte oczy, dziubek, wciągnięte usta, głowa odwrócona lub przechylona (MediaPipe, ADR-0020) |
| blendshapes | 52 liczby 0..1 z MediaPipe Face Landmarker opisujące ruch twarzy (np. `eyeLookOutLeft`, `eyeBlinkLeft`, `mouthPucker`, `jawOpen`); `frame_pick.expression` liczy z nich wzrok i minę |
| yaw / pitch / roll | obrót głowy w stopniach: w bok / góra-dół / przechył (macierz MediaPipe); okładka: najwyżej 10° / 12° / 9° |
| mishear | whisper nie usłyszał słowa, które w filmie jest wyraźne (głos ≥ 10 dB nad muzyką albo słychać je w krótkim oknie); `words_check sound` daje wtedy WARN, nie FAIL (ADR-0021) |
| stemy głosu / podkładu | dwa osobne ślady audio (sam głos i muzyka+efekty) wyrenderowane z grafu `assemble.audio.args.json`; z nich `words_check` mierzy, o ile dB głos jest nad podkładem |
| „not measured” | `words_check` nie mógł zmierzyć flagi (brak stemów, brak miejsca na osi, ffmpeg padł): zostaje FAIL |
| „not judged” | `short.punch` przy < 10 s twarzy z miejscem na punch: wynik 99 z tym opisem w raporcie, short oceniają reguły kart (ADR-0021) |

## Synchronizacja obrazu i dźwięku (ADR-0022)
- **desync** — o ile ms głos gotowego filmu jest za (+) albo przed (−) ustami, względem nagrania; `lip_check.py` mierzy go na kawałkach bez kart (ruch obrazu + obwiednia głosu).
- **siatka klatek nagrania** — czasy klatek `v0 + k/30` (film 2026-11-04: `v0` = 0,033 s, dźwięk od 0); `timeline.snap_in` stawia `-ss` tuż przed najbliższą klatką, żeby obraz i dźwięk kawałka zaczynały się w tym samym miejscu.
- **opóźnienie łańcucha audio** — ile ms filtry `audio` planu przesuwają głos (afftdn 25 ms, alimiter 5 ms bez `latency=1`); `av_latency.chain_ms` mierzy je sygnałem testowym, `assemble.py` je odcina.

## Mapa funkcji (ADR-0023)
- **funkcja (capability)** — rzecz, którą pipeline umie dać filmowi: typ karty, opcja specu karty/sceny (`opt.behind`), element sceny, tło, wejście, klucz planu, menu; wpis `kind.name` w `style/capabilities.json` z właścicielem (karta roli) i bramką.
- **use** — dla formy (long/short): `required` (w filmie albo `skip cap.<id>` z powodem), `report` (WARN, gdy nieużyta), `infra` (kod robi zawsze), `never` (nie dla tej formy, z `why`), `menu` (lista do wyboru — memy, palety, moody, dźwięki kart; `brief` pokazuje wartości z kodu, film nie jest z nich rozliczany).
- **punkt designu** — numerowana pozycja `## Order of work` w `docs/designs/*.md`; wiersz `design:<plik>:<n>:<forma>` w rejestrze badań.


## Cięcie
- **dubel (retake)** — to samo zdanie powiedziane dwa razy, bo pierwsze się nie udało; w filmie zostaje jedno, lepsze ujęcie. Bramka `long/short.retakes` (`film_check.retakes_left`: te same 4 słowa 2x w 20 s czasu filmu, bez skipu); powtórzenie celowe = klucz w planie `retakes_ok` z całą powtórzoną frazą i powodem.
- **dubel słyszany w cięciu (`retake_check.py`)** — druga droga wykrycia dubla, w dry runie: dźwięk cięcia dzielony na wypowiedzi po pauzach, każda transkrybowana osobno, potem ta sama reguła co wyżej (`retakes.py`, wspólna dla obu dróg). Powód: transkrypt całego nagrania zgubił jedno z dwóch podejść (fragment 2026-11-14, 1:00), więc plan słów dubla nie widział. Final nie odpala jej ponownie: bez zaliczonego dry runu final nie rusza (`dry_run.py`), a cięcie jest to samo.
- **muzyka pod głosem (`music_check.py`)** — bramka longa: mediana „głos minus podkład” w oknach z mową ma leżeć w 14–28 dB (stałe `MIN_DB` / `MAX_DB`), mierzone na rozdzielonych ścieżkach z grafu audio `assemble.py`. Poniżej = muzyka walczy ze słowami, powyżej = muzyki nie słychać (fragment 2026-11-14: 48 dB). Strojenie filmu = dane planu: `music_db`, `music_duck` (`threshold`, `ratio`, `mix`; `mix` < 1 = podłoga, muzyka trzyma jeden poziom pod głośnym i cichym słowem). Zakres ustawiony na jednym fragmencie: po pierwszym filmie z inną muzyką sprawdzić i wpisać wynik do NOTES_LOG.
- **czyszczenie głosu (`voice_clean`)** — klucz planu `"voice_clean": "dfn"`: głos surowego cięcia przechodzi przez DeepFilterNet (`voice_clean.py`, binarka poza repo: `VP_DEEP_FILTER` albo `~/.local/share/vp-voice/dfn/deep-filter`) przed łańcuchem `audio`; łańcuch nie ma wtedy `afftdn` ani `acompressor`. Pomiary wyboru: nagłówek `voice_clean.py`.

## LinkedIn (`linkedin.py`, ADR-0009, ADR-0027)

| termin | znaczenie |
|---|---|
| spec | `<dir>/linkedin.json`: tekst posta, hashtagi, pierwszy komentarz i media (`carousel`, `video` albo `grafika.png` obok) |
| kod akceptacji | 12 znaków skrótu tego, co wychodzi publicznie (tekst, tytuł/alt text, komentarz, bajty pliku); drukuje go dry run, `--publish` i kolejka go wymagają |
| dry run | `linkedin.py publish <spec>` bez `--publish`: sprawdza token i autora, pokazuje treść i kod, nic nie wysyła |
| rekord | `<dir>/linkedin.published.json`: zakładany przed pierwszym zapisem do LinkedIn; `published` = post jest, `pending`/`unknown` = mógł wyjść |
| SEEN | `~/.local/state/vp-linkedin/seen/`: ten sam tekst posta z innego katalogu = odmowa (bez duplikatów) |
| kolejka | `~/.local/state/vp-linkedin/queue.jsonl`: pozycje (czas Europe/Warsaw, spec, kod akceptacji) dla `run-due` |
| `waiting` / `due` / `done` | czas nie minął / minął, do publikacji / rekord `published` |
| `late` | czas minął o > 3 h (`MAX_LATE_H`): nie publikujemy starych postów hurtem |
| `stuck <stan>` | rekord istnieje, ale nie `published`: publikacja przerwana, sprawdź profil (RUNBOOK) |
| tik | jedno uruchomienie timera (co 15 min): najwyżej jeden post |

## Podcast (ADR-0031)
- **L / R** — osoba po lewej / po prawej stronie kadru szerokiego (tak widzi to kamera, nie widz z miejsca rozmówcy).
- **ujęcie `wide`** — cały kadr z obiema osobami; `L` / `R` — wycinek jednej osoby z tego samego nagrania 4K („wirtualny multicam”).
- **`stack`** — short 9:16 z dwoma panelami: L na górze, R na dole; napisy na styku.
- **backchannel** — krótkie „mhm”, „no”, śmiech słuchacza; nie odbiera głosu i nie przełącza ujęcia (`backchannel_s`).
- **ruch ust** — miara mówcy w `podcast_faces.py`: zmiana obrazu w dolnej części twarzy między klatkami, każda osoba względem swojej mediany.
- **motyw `dworak`** — kolory kanału ArkadiuszDworak.pl (`style/themes/dworak.json`, wariant ciemny strony); wybór przez `work/theme.json`. Nasze filmy zostają na motywie domyślnym / `cetus`.
- **`word_punches`** — EDL trybu podcast, tylko 9:16 (16:9 rozmowa ich nie ma, VISUAL-LONG VL4): `[{t, amt, speed}]` = czasy filmu najazdów na słowa z `emph`; `podcast.py` kładzie je na kawałkach (`build_edl` nie zmienia zoomu segmentów).
- **rodzaj materiału (`content_kind.json`)** — `solo` (jedna osoba do kamery, reguły jak dotąd) albo `talk` (dwie osoby w jednym kadrze, reguły podcastu). Mierzy `content_kind.py` (klatki z całego nagrania, YuNet, progi `style/content_kind.json`; niejasno = solo + WARN); czyta `kind.is_talk()`: klucz `"podcast"` w planie wygrywa, bez niego pomiar, bez pomiaru solo. ADR-0032.
- **`punch_off`** — EDL trybu podcast: `[[od, do], ...]` okna kart nad twarzą (`SIDE_BOX`, nie `beside`), pod którymi nie ma najazdu; raport `podcast.py`: `punches`, `punch_under_card` (pod kartą), `punch_skipped` (na stacku albo za blisko cięcia), `stack_under_card`.

## Objaśnienie jak u arjay (style/REF-shorts-arjay.md, ADR-0028)
- **look paper** — jasna strona sceny (`"look": "paper"`): ciepła biel, białe karty, czarny tusz, jeden limonkowy zakreślacz (ton `lime`).
- **cam grow** — kamera sceny kadruje tylko elementy już na ekranie; pierwszy wypełnia pole, kadr poszerza się z każdym wejściem (`grow_alone`: element sam na karcie wypełnia wolne pole, aż wejdzie następny; `grow_zmax`).
- **set / set_cell / state** — zmiana w tym samym elemencie na słowo: nowa wartość pigułki, liczby, komórki tabeli; wiersz zapalony (bad/ok/hl/off).
- **tag** — etykieta (osoba, rzecz) z linią prowadzącą do pudełka albo wiersza (`"tabela.1"`).
- **kotwica wiersza** — `"<id>.<n>"`: n-ty wiersz okna, terminala, czatu, tabeli albo linia kodu, mierzone w Chrome (`gfx/anchor_lib.mjs`).
- **scene_beat / scene_concrete** — bramki (warn): scena zmienia coś co <= 2,5 s; najwyżej 1/3 wierszy to szare `~`.
- **gramatyka obrazu** — reguła „rodzaj myśli -> rysunek”: proces = `flow`, ilość = `grid`, porównanie = `bars`, czas = `timeline`, wybór = `quiz`, rzecz/stan = `form` (style/REF-shorts-arjay.md).
- **scene_visual** — bramka (warn): najwyżej połowa własnych elementów sceny tylko pisze (`chip`, `text`, `say`, `big`, `stat`, `steps`).

## Kolor i memy (ADR-0034)
- **ściana wzorcowa** — pudełko kadru bez ludzi (`style/color_ref.json` `box`), którego kolor `color_ref.py` trzyma stały mimo auto-ekspozycji telefonu; `off` = w pudełku coś się rusza, obraz bez korekty.
- **rejestr memów** — `render/meme_ledger.json`: szablony memów każdego filmu; `meme_fresh` nie pozwala na powtórkę w filmie ani z 3 ostatnich filmów.

## Płynność (`smooth_check.py`)
- **puls klatki kluczowej** — skok obrazu na klatce kluczowej x264 (domyślnie co 250 klatek = 8,33 s) względem klatek obok; przy słabym kodowaniu widać go jako „klatkowanie co parę sekund”. Limit 1,8x.
- **podwojona klatka** — klatka równa poprzedniej, gdy obraz wokół się rusza (zgubiony ruch).

## Klon stylu (ADR-0035, `docs/designs/house-style.md`)
- **rama (frame)** — stała część stylu marki: siatka, kafel twarzy, akcent, kształt karty, fonty, ruch, napisy (`docs/designs/house-style.md`, ADR-0035); powtarza się w każdym shorcie.
- **skin** — rama w kolorach jednej marki (`style/themes/kamiljan.json`, `dworak.json`).
- **typ ekranu** — rama jednego rodzaju ekranu (karta cytatu, licznik, wachlarz kart…, 19 typów z C4); treść w środku nowa za każdym razem.
- **beat** — 1-2 s mowy, na które przypada jedna zmiana obrazu (nowy obiekt albo nowy stan sceny).
- **myśl (thought, `scene_map`)** — słowa jednej idei, dowolnej długości; w `scene_map.json` ma kształt (`shape`: title, quantity, sequence, relation, list, compare, time, choice, thing, proof, contrast), pomysł (`idea`) i elementy sceny, które ją rysują; myśl bez karty = sam mówca. Myśl to nie beat: myśl może mieć kilka beatów.
- **unveil** — element sceny ląduje rozmyty i wyostrza się w 0,1 s na swoim słowie (ukryty 0,6–2,5 s; K52/R45). Nie działa na tag/ring/cursor/line (`NO_UNVEIL`). `reveal` to osobne pole quizu (która odpowiedź jest dobra).
- **kinetic word** — duże słowo (`big`) na kanwie 9:16 z głębią (`depth`) i ruchem znaczenia (`verb`: grow, shrink, rise, sink, fall, shake; `verb_at`), K50.
- **ruch na jeden element (focus, `focusProblems`)** — short ma choć jedną scenę, w której kamera staje na jednym elemencie (stop `on` albo zoom ≥ 1,1x), zrzut robi push-in (`crop_at`) albo `big` rośnie; `cam: grow` (cały rysunek) się nie liczy (N68).
- **luźne elementy (`LOOSE_KINDS`)** — chip, tag, text, stat, check, big…: pod pasem napisów same takie = „stare kawałki rozsunięte”, scena odpada (K24).
- **lista nazw (`style/names.json`)** — produkty z pisowniami Whispera; nazwa powiedziana w myśli wymaga pliku logo z planu (`logos`) na elemencie albo `logo_why` (K11). Obok: `FACT_CUES` (fakt -> zrzut źródła z zoomem/zaznaczeniem, K29) i `BACK_CUES` (powrót -> flow `back`, K39) w `scene_map.py`.
- **biblia filmu** — świat, rekwizyty i metafory jednego filmu, z których powstają ekrany jego beatów.
- **pasmo (band) p10/p50/p90** — rozrzut miary w shortach referencyjnych; nasz short zalicza, gdy mieści się w paśmie (`style_measure.py`).
- **karta cytatu (`quote`)** — scena z cytatem jak powiedziany; fragment w `*gwiazdkach*` dostaje zakreślenie na `sweep_at` (README › Scena).
- **bliźniak układu** — dwie sceny filmu z tymi samymi elementami w tych samych miejscach (rodzaj + komórka siatki 120 px); bramka `scene_unique` chce >= 62 % scen bez bliźniaka.
- **rekwizyt (`prop`)** — element sceny rysujący przedmiot z sensu zdania (młotek sędziowski, kostka, lupa) zamiast karty UI; `src`: `ph:`/`tb:` ikona z biblioteki albo `file:` obrazek (3D z Blendera, wycięty obrazek AI); `gfx/prop_lib.mjs`, ADR-0036/0037.
- **`over` (rekwizyt na obiekcie)** — rekwizyt położony celowo na elemencie, który obrazuje (lupa na odpowiedzi AI); bez etykiety nie jest nakładką w `scene_check`.
- **bake-off rysunków** — ten sam short w kilku sposobach rysowania (A karty, B ikony, C AI, D maskotka, E Blender 3D), porównany obok siebie; `docs/designs/2026-12-04-drawing-bakeoff.md`, wybór Kamila -> `style/NOTES_LOG.md`.

## Mówca w kafelku (shorty, 2026-12-05)
| Termin | Znaczenie |
|---|---|
| kafelek mówcy (tile) | zaokrąglony prostokąt z mówcą na dole kadru 9:16 (`face_box` karty, wzór IVRhHcmFAcE: x 90, w 900, top 1330) |
| breakout | klucz karty (px): głowa mówcy wychodzi nad górną krawędź kafelka; jedno wysokie cięcie daje kafelek i głowę, maska osoby z `breakout.py` (RVM); głowa dotykająca góry wycinka zatrzymuje render |
| zoom tylko na pełnej twarzy | `framing.flat_under_cards`: segment pod kartą split / split_full / corner ma zoom 1.0 (punch-in tylko gdy twarz jest na cały ekran) |
| `sfx_density: sparse` | gramatyka dźwięku refów: na scenę jeden pop + tylko fizyczne uderzenia, bez whooshy (`music/scene_sfx.py` `events(..., sparse=True)`) |
| AIR (powietrze) | `gfx/scene_check.mjs` AIR = 24 px: dwa sąsiednie elementy sceny (obok siebie albo jeden nad drugim) mają co najmniej tyle przerwy; styk albo kilka px nakładki = kolizja (NOTES_LOG 96) |
| `caption_band` | klucz sceny 9:16 [y0, y1] w px kadru: pas napisów, który zostaje pusty; scena pełnoekranowa rysuje nad NIM i POD nim (stała kamera, `safe_h` do y 1640); build_edl sprawdza, że pas obejmuje linię napisów (NOTES_LOG 94) |
| `snap_to_cuts` | `framing.snap_to_cuts` w build_edl: początek / koniec karty 9:16 bliżej niż 0.15 s od cięcia ląduje na cięciu (bez mignięcia twarzy; nie w shortach podcastu) |
| `r_no_flash` | reguła `accepted.py`: twarz sama między kartami albo przed pierwszą trwa >= 0.5 s albo wcale (NOTES_LOG 95) |
| `card_hold` | `framing.card_hold` w assemble: gdy snap_to_cuts wydłużył okno karty, a jej .mov ma długość ze specu, ostatnia klatka karty jest trzymana (tpad) do końca okna; bez tego kafelek twarzy wisiał sam 2-3 klatki (NOTES_LOG 102) |
| `clean_edges(cuts)` | `behind.clean_edges`: średnia maski osoby z kilku klatek, która nie sięga przez cięcie (`cuts` = klatki nowych ujęć); breakout.py zeruje też stan RVM na cięciu i na starcie okna (duch poprzedniego ujęcia, NOTES_LOG 102) |
| `music_engine` / `music_source` | klucz planu: podkład z ACE-Step 1.5 (`music/ace_bed.py`, ADR-0039); `music_source` w edl i ledgerze = co faktycznie gra ("ace" albo "synth" po awarii) |
| `fan` | kawałek sceny: 2-6 numerowanych kart w wachlarzu (numer szeryfowy, kafel ikony, etykieta), rozdawane po kolei; pola `cards` [{text, icon, at}], `w`, `tilt`, `step` (NOTES_LOG 105) |

- **fan flip / flip_at** (scene piece `fan`): cards dealt face down (coloured back, big serif number), each turns on its own
  `flip_at` (default: one after another after the deal). Taken from morenicksaraev1 AHnu2aWEiX0 (NOTES_LOG 109).
- **replayProblems** (gfx/scene_check.mjs): a chat that goes on after a cut (its first bubble = the bubble the previous screen
  ended on) and one prompt split into two code blocks of the same title are clashes: one screen, one block (NOTES_LOG 106-107).
- **card_clock** (`card_clock.py`): a short's gen.py times pieces and cards in FILM seconds from the cut it just made
  (edl.json, same keeps); build_edl shortens pauses inside a keep, so source times drift and cards overlap. run_short.sh runs
  gen -> edl twice for such a gen.py (short "bramka" 2026-12-05).
- **bg "flow"** (scene background): grid + two blurred cyan aurora patches + three thin sliding waves, the kamiljan.com hero
  recipe on paper; required in every drawn scene of a short (accepted.py, NOTES_LOG 111).
- **terms.fix / style/terms.json**: words whisper mishears, fixed by build_edl before any caption (OBSYDIANA, NOTES_LOG 108).
- **review hub** (`review_player.py hub`, port 8790): a list of every short sent to dry, the ones that wait first; each has a page of
  its own with "Git" (watched, nothing to fix, the full render may start; no consent to publish), "Popraw" (a note at this second) and
  "Wyślij notatki: popraw" (ADR-0041, NOTES_LOG 123, 244).
- **inbox** (`style/kamil_inbox.jsonl`): notes Kamil sent from the hub; readiness state `inbox` until an item learns each
  one (gate, or `one_off` + `fixed`); a full render waits for it (NOTES_LOG 124).
- **one_off**: a readiness_kamil item that closes inbox notes fixing one film only (needs `fixed`); listed for Kamil.
- **K / L / N / R ids**: K = Kamil remark item, L = NOTES_LOG row item (added 2026-12-05), N = NOTES_LOG row in the
  readiness report, R = creator (reference) lesson.
- **over_face** (end card spec, 9:16): the end card lies over the last face frame with a scrim from the bottom, as the
  ref shorts end; without it the dark board covers the frame (NOTES_LOG 149, K102).
- **card echo**: a 9:16 card line (`say` / `text`, >= 2 words) whose words are >= 60 % of the caption shown with it; the
  card draws the idea, the caption carries the spoken words (accepted `r_card_echoes_caption`, NOTES_LOG 151, K104).
- **opening piece** (`OPEN_S`, gfx/scene_lib.mjs): a piece of a 9:16 card that comes in by 0.05 s; it is drawn in its end
  state on the card's first frame, so a card switch never shows bare paper (NOTES_LOG 150 + 152, K103 + K105).
- **half fill** (`halfFillProblems`, `HALF_FILL_MIN`, gfx/scene_check.mjs): on a 9:16 full-screen card with a `caption_band`, the share of each half (over / under the captions) that its pieces' box covers; under 40 % for more than 1.5 s fails the card (K107, orch-halfempty-fullcards).
- **web card opening** (gfx/render.mjs `web()`): a 9:16 web card is drawn on frame 0, no fade of the page background and no pop of the window; `WEB_CODE` puts web() and template.html in the web card's cache key (K106).

## Twarde bramki longa (ADR-0040 zmiana 2026-12-06)
- **behind_spread** — WYCOFANE 2026-12-14 (Kamil: „wywalmy calkowicie te logike z tymi napisami za glowa”): zamiast niej `long.no_behind` (zero napisów za głową) i `long.maxim_quotes` (cytaty na dole, `style/QUOTES-long.md`).
- **zoom pulse** — kamera cofa zoom i zaraz znów wjeżdża (spadek, potem wzrost w ciągu 1,5 s); zakazane (`long.zoom_pulse`); kolejne pchnięcia na słowa dodaje `framing.push_on`, zawsze w górę, do `ZOOM_CAP`.
- **tail live** — koniec filmu gra nagranie do końca zamiast zamrożonej ostatniej klatki (`tail` w EDL <= 0,6 s).
- **paper look** — karta tekstowa longa (kw, count, lower, cta, end, chap) na jasnej kartce jak rysowane sceny, `"look": "paper"`; ciemne panele starego szablonu nie przechodzą (`long.card_look`). Karta końcowa leży na jego ostatnich słowach (`"over_face": true`), nie po filmie.
- **bed w częściach** — podkład ACE dłuższy niż 600 s składany z części po 540 s z crossfade 6 s (`ace_bed.parts`); awaria ACE zatrzymuje film, syntezator tylko z `ACE_FALLBACK=synth` (ADR-0039 zmiana).
- **trzy stany longa** — tylko on (face), osobny ekran (screen), on + rzeczy obok (beside); udział każdego w pasmach dla filmu i każdej tercji (`long.layout_balance`).
- **named screen** — repo, strona albo narzędzie, które nazywa; wpis `bible.json` `screens` {"say": regex, "what"} musi mieć kartę web albo zrzut w 5 s od słowa (`long.named_screens`).
- **write-on** — tekst cytatu / posta pisze się sam na ekranie (`scene_check` unwritten); `write: false` tylko z `write_why`.

## Render: wejście, kawałki, okna (2026-12-09)
- **zdublowana klatka w ruchu** — klatka nagrania równa (albo prawie) następnej, gdy obraz się rusza: telefon gubi klatkę i powtarza poprzednią; liczy `smooth_check.doubled`, przed montażem `ingest_check.py` (ADR-0048)
- **rough cut (`rough.mkv`)** — sklejone kawałki nagrania przed grafiką (stage 1); obraz końcowy rysuje stage 2
- **kawałek (piece, `segs/`)** — jeden wycięty fragment nagrania w `render/<film>/segs`; nazwa niesie czasy, kadr i klucz treści nagrania `_s<klucz>` (ADR-0047); `_pv` = szybki kawałek podglądu panelu
- **okno (window)** — odcinek stage 2 renderowany osobno i sklejany (`chunks.py`); ile naraz = `fit_memory` wg `MemoryMax` jednostki (ADR-0046)
- **klucz treści** — `ingest_check.content_key`: rozmiar + 3 próbki po 8 MB; kopia pliku = ten sam klucz, naprawione nagranie = nowy
- **preflight dipów** — `words_check.py mix`: każde wypowiedziane słowo ≥ 10 dB nad muzyką+sfx, z grafu audio przed obrazem

- **karta stylu muzyki (style card)** — wpis w `music/style_cards.json` (gatunek, epoka, instrumenty, faktura, produkcja, nastrój, pasmo BPM, tonacje); `music_engine.card` zamiast ręcznego opisu, `music/brief.py` robi z niej zapytanie do ACE (ADR-0052)
- **tier silnika muzyki** — `music_engine.tier`: `turbo` (2B, 8 kroków) albo `xl-sft` (4B); `lm` = planer 5Hz; `device: gpu` = przez `gpu-job` (ADR-0052)
- **osobny ekran końcowy shorta** — ciemny ekran po ostatnim słowie (1,5-3 s), nie na twarzy (jak opublikowane 02/03; K139, NOTES_LOG 185)
- **CHIN_AIR** — odstęp brody od dolnej krawędzi kafelka twarzy w shorcie (≥ 60 px; K140)
- **dźwięki z natury (sfx_nature)** — dźwięk efektu wynika z tego, co robi dany element (≥ 4 rodzaje, żaden > 50 %; K138)

## Ścieżki produkcji i Nowości AI (ADR-0050)

| Termin | Znaczenie |
|---|---|
| ścieżka (path) | jeden sposób produkcji filmu w repo, z własnym wejściem i bramkami; lista i granice: `docs/PATHS.md` |
| B1-B3 (Nowości) | bramki przed nagraniem odcinka Nowości (`news/pre_gates.sh`): miesiąc, notatki, siła tematów. Tylko ścieżka 4 |
| G1-G6 (Nowości) | bramki odcinka Nowości (`news/gates.sh`): głos, nagrania, opis, notatki, kompletność, obejrzenie filmu. Nie mylić z bramkami `film_check` |
| `NEWS_DATA` / `NEWS_EPISODE` / `NEWS_AVATAR` | zmienne ścieżki 4: dane poza repo, folder odcinka, klon głosu (`news/paths.py`) |
| `CODE_VERSION` | plik w folderze odcinka Nowości: commit, z którego odcinek powstał |
| crosspost | reguła: co idzie na YouTube, co na LinkedIn (`style/crosspost.json`); każdy short z YouTube ma post wideo na LinkedIn w tym samym dniu, po YouTube (`crosspost.py`, ADR-0027 aneks 2026-12-19) |
| post wideo (LinkedIn) | post z plikiem shorta (`"video"` w `linkedin.json`), link do shorta i longa w pierwszym komentarzu |
| karta artykułu (LinkedIn) | post `article`: link do artykułu na blogu z miniaturą (`grafika.png`), tytułem i opisem; inaczej niż „artykuł” na blogu |
| podobieństwo postów | udział wspólnych 5-wyrazowych fraz z innym postem kolejki, bez ostatniego akapitu (stopki); od 10 % `queue add` odmawia (`style/linkedin.json` › `similar`) |
| prawdziwy ekran (`own_screen`) | nagranie jego własnego narzędzia (screen-demo) w oknie obok PiP zamiast rysunku; myśl wskazuje okno polem `"screen"` (ADR-0053) |
| `data_research` | krok researchu liczb u źródła (`<work>/data_research.json`); myśl wskazuje wpis polem `"data"`, scena pisze liczbę ze źródłem |
| element `yt` | strona filmu na YouTube narysowana w scenie (tytuł, kanał, komentarze); wymagana, gdy mowa o komentarzach pod filmem |
| element `phone` | narysowany telefon pokazujący prawdziwe zrzuty jego aplikacji (`shots`, `show`), nie rysowane ekrany |
| miękkie przełączenie (switch) | jedno przejście na zmianę ekranu: wszystkie warstwy wchodzą i wychodzą razem (`switches.py`) |
| „together” | słowa „jednocześnie / w tym samym czasie”: dwa ruchy myśli startują w tym samym momencie (`scene_map.py`) |
| moved edge | a keep whose `t0` / `t1` lies inside speech, so it cuts words that no named cut covers; `transcript_check.py` wants them said again right beside it |
| said in two goes (C15) | a word that was started, broken off and said again, with both kept by the cut (`edges.py`) |
| proof of an exception | plan keys `retake_covered` and `c15_heard`: what a check verifies on every run instead of being switched off ([ADR-0055](adr/0055-exceptions-need-proof.md)) |
| `person_name` | a person's name found on a capture without any list of clients: a capitalised first name (`style/first_names_pl.txt`) beside another capitalised word (`privacy.py`) |
| pop | a burst of air in the microphone: 30-150 Hz, 20-60 ms, 12 dB over the voice's own low band (`mic_repair.py`) |
| production of a bed | the balance of low and mid and the stereo width of generated music, measured against 40 references (`music/bed_quality.py`, [ADR-0054](adr/0054-music-bed-quality-against-reference-stems.md)); not its style |
| thing at rest (`props.supported`) | a drawn thing that is not moving: it stands on the ground line, on another thing, or hangs from an anchor (`gfx/scene_check.mjs`) |
| `orphan_label` | a label still on screen after the thing it names fell or left |
| composition (of a short's card) | how a 9:16 card fills the free area over the head, measured on what is painted at the moments of its words (`gfx/compose_lib.mjs`) |
| focus (of the camera) | the one time a card's camera closes onto the piece being said and goes back; written by `scene_fit.py` |
| value lead | how long a value stands on screen before the word that says it: 0.6 s at most (`scene_map.py`) |
| finished screen (`SCENE_HOLD`) | a drawn card after its last drawing move; it stays 2.5 s |
| test render (dry run) | the whole film small and fast, for the checks and the preview; the full render follows it |
| frozen copy | the copy of a run script in `render/` that a run really reads (`freeze.sh`); an edit to the checkout reaches the next run |
| face tile | the box under a short's card with the speaker in it; `breakout` = the rows over it into which the cut-out head reaches |
| `face_anchor` | where in the face tile the face sits, as a share of its height; set by `tile_head.py` when the chin needs room |
