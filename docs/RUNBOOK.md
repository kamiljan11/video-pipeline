# RUNBOOK

Bramki dźwięku i cięć (`sfx_audible`, `cut_edges`, `broken_words`): co zrobić po FAIL -> [sfx-library.md](sfx-library.md).
Words, captions, voice, music, private data: what to do when one of these checks stops the film -> [when-a-check-stops.md](when-a-check-stops.md) (English).

## LinkedIn: kolejka i timer (`linkedin.py`, ADR-0009, ADR-0027)

Wszystko na laptopie (`kamil-jan`); token `~/.config/linkedin/token.json`, stan `~/.local/state/vp-linkedin/`.

| sytuacja | co zrobić |
|---|---|
| Włączyć timer (decyzja Kamila) | `bash deploy/install-units.sh --enable-timer` |
| Po zmianie w `deploy/` | `bash deploy/install-units.sh` (kopie, nie linki: link do `~/Dane` znikał po każdym restarcie, 09.12); timer zostaje w swoim stanie (wyłączony = wyłączony); sam test: `bash deploy/install-units.sh --check` |
| Cofnąć drop-iny OOM | `rm ~/.config/systemd/user/vp-.service.d/{10-heavy-slice,20-oom-victim}.conf ~/.config/systemd/user/app-com.anthropic.Claude-.scope.d/95-oom-avoid.conf && systemctl --user daemon-reload` (ADR-0046) |
| Po restarcie timer `not found` | `bash deploy/install-units.sh` (stare linki zamienia na kopie) |
| Wyłączyć | `systemctl --user disable --now vp-linkedin-run-due.timer` |
| Czy timer chodzi | `systemctl --user list-timers vp-linkedin-run-due.timer`; bez sesji tylko z lingering (`loginctl show-user $USER -p Linger`) |
| Powiadomienie „LinkedIn: post nie wyszedł” | `OnFailure=` przebiegu z exit 1; przyczyna w logach, dalej wiersze niżej |
| Logi | `journalctl --user -u vp-linkedin-run-due.service -n 100`; nieudane przebiegi: `systemctl --user --failed` |
| Co jest w kolejce | `python3 linkedin.py queue list` (stan: `waiting`, `due`, `done`, `late`, `stuck <stan>`) |
| `late` (laptop był wyłączony > 3 h) | post nie wyszedł; `queue remove <spec>`, potem `queue add <spec> --at "<nowy czas>" --approve <ten sam kod>` |
| `stuck unknown`/`stuck pending` | post mógł wyjść: sprawdź profil (Aktywność > Posty). Jest: wpisz `"state": "published"` i URL do `<dir>/linkedin.published.json`. Nie ma: skasuj ten plik; następny tik opublikuje |
| `N failed publish attempts` | przyczyna w journalu (`FAILED ...`); napraw (token, plik, treść), potem `queue remove` + `queue add` (zeruje licznik prób) |
| `approval code is X now, Y when queued` | plik zmienił się po akceptacji (np. ponowny render shorta): nowy dry run, nowe OK Kamila, `queue remove` + `queue add` z nowym kodem |
| Token wygasa (stop 3 dni przed) | `python3 ~/infisical/infisical_bridge.py run --secrets LINKEDIN_CLIENT_ID,LINKEDIN_CLIENT_SECRET -- python3 linkedin_auth.py` (Kamil klika „Zezwól”) |
| Pierwszy komentarz nie wyszedł (exit 1, `FAILED`/`UNKNOWN`) | `python3 linkedin.py comment <spec>` (przy `UNKNOWN` najpierw sprawdź pod postem, potem `--checked`) |
| Repo przeniesione / po merge | popraw ścieżkę w `deploy/vp-linkedin-run-due.service` (`WorkingDirectory`, `ExecStart`, `ConditionPathExists`), potem `bash deploy/install-units.sh` |

## Crosspost: każdy short z YouTube ma post na LinkedIn (`crosspost.py`, ADR-0027 aneks 2026-12-19)

Reguła jest danymi: `style/crosspost.json` (co idzie na YouTube, co na LinkedIn). Timer `vp-crosspost-check.timer` (08:00 i 13:00) tylko czyta: kanał przez YouTube Data API (token `~/.config/youtube-upload/token.json`) i kolejkę LinkedIn. Nic nie publikuje.

| sytuacja | co zrobić |
|---|---|
| Powiadomienie „Crosspost: short bez posta albo kontrola nie ruszyła” | `journalctl --user -u vp-crosspost-check -n 50` albo od ręki `python3 crosspost.py channel`; każdy wiersz `FAIL crosspost: short <id> ...` mówi, czego brakuje |
| `no LinkedIn post links it` | short nie ma posta: `<dir>/linkedin.json` z `"video": "short.mp4"`, tekst wg `style/LINKEDIN.md` (inny niż posty filmu, bramka podobieństwa), pierwszy komentarz z linkiem do longa i `youtube.com/shorts/<id>`; `linkedin.py publish <dir>/linkedin.json` (dry run), `queue add --at` w dniu publikacji na YouTube, po niej |
| `is before YouTube` / `is not on <dzień>` | `queue remove <spec>`, potem `queue add` na ten sam dzień co YouTube, po godzinie publikacji |
| `will not go out (stuck …/late/out of publish attempts)` | post jest w kolejce, ale sam nie wyjdzie: najpierw wiersz z tabeli LinkedIn wyżej dla tego stanu, potem `python3 crosspost.py channel` jeszcze raz |
| `vp-linkedin-run-due.timer is not active` | posty z kolejki nie wyjdą: włączenie timera = decyzja Kamila, potem `bash deploy/install-units.sh --enable-timer` |
| exit 2, `FAILED crosspost channel: HTTPError … invalid_grant` | token YouTube cofnięty lub wygasł: ponowna autoryzacja tokenu z `~/.config/youtube-upload/token.json` (`yt_publish.py auth` go NIE odnawia: zapisuje własny w `~/.config/vp-youtube`) tym skryptem, który ten plik zapisał (na laptopie właściciela, poza repo), potem `python3 crosspost.py channel` |
| `FAILED crosspost channel: URLError` / `TimeoutError` | brak sieci; następny przebieg (13:00 lub jutro 08:00) sprawdzi znowu, od ręki `python3 crosspost.py channel` |
| Jeden short przed uploadem | `python3 crosspost.py short <id> <publishAt>` (exit 1 = brak posta); `publish_check.py` robi to dla `"shorts"` w `publish.json` |
| Timer nie chodzi | `bash deploy/install-units.sh` (włącza go zawsze, bo tylko czyta); test: `bash deploy/install-units.sh --check` |

## Nagranie na wejściu: `ingest_check.py` (2026-12-09)

Każdy film (run_v4.sh i run_short.sh) zaczyna od `ingest_check.py gate`: zdublowane klatki w ruchu < 20, jest dźwięk; skan raz na treść pliku (`~/.cache/vp-ingest/`).

| sytuacja | co zrobić |
|---|---|
| `FAIL ingest ...: N doubled frames in motion` | `systemd-run --user --wait -p MemoryMax=8G .venv/bin/python ingest_check.py repair <rec.mp4> <work>/rec_fixed.mp4` (37 min 2K ≈ jak 08.12), potem `src` w planie -> `rec_fixed.mp4` |
| `FAIL ingest ...: no sound stream` | nagranie bez dźwięku: zły plik albo nagranie z osobnego mikrofonu, najpierw zmiksuj |
| `WARN ingest ...: variable frame rate` / `not 1/fps s apart` | ostrzeżenie; smooth_check na wycięciu powie, czy przeszkadza |
| nagranie z kilkoma zdublowanymi klatkami, a render ma ruszyć teraz | jeden przebieg z wyższym progiem: `VP_INGEST_GATE_MAX=40 bash run_v4.sh ...` (zapisz powód w notatce filmu); stały próg = `GATE_MAX` w `ingest_check.py` |
| `FAILED ingest_check <film>: TIMEOUT after N s` | zawieszony ffprobe/dekoder; sprawdź plik (`ffprobe`), limit: `INGEST_TIMEOUT` (domyślnie 3600 s, skan 35 min 2K = 159 s) |

`repair` = `flowmid.py`: klatka-kopia zastąpiona klatką pośrednią z optycznego przepływu (OpenCV DIS) między sąsiadami; dźwięk i przesunięcie startu bez zmian. Skan zapamiętany po kluczu treści (rozmiar + 3 próbki po 8 MB); zmiana reguły (`NEAR_*`, kod `copies`/`smooth_check`) sama unieważnia zapamiętane skany.

## Publikacja jako bramka: `publish_check.py` (H, 2026-12-09)

Po uploadzie longa rola pakowanie (`team/roles/pakowanie.md`) zapisuje `<out>/publish.json` krok po kroku (kształt w docstringu `publish_check.py`): YouTube `video_id`, test A/B (≥ 3 pary + zrzut), posty YT o tych samych godzinach co posty LinkedIn, każdy spec LinkedIn w kolejce albo opublikowany, blog widziany na żywo (HTTP 200 + czas). Sprawdza: `python3 publish_check.py <out>` albo `film_check.py <work> --out <out> --phase publish` (pozycja `out.published`).

| sytuacja | co zrobić |
|---|---|
| `linkedin: ... neither in the queue nor published` | `linkedin.py add ...` dla tego specu (decyzja Kamila: kolejka = publikacja) |
| `linkedin queue: ...:N is not JSON` | popraw linię N w `~/.local/state/vp-linkedin/queue.jsonl` (linkedin.py też na niej staje) |
| `ab_test ...` | YT Studio → Test & Compare (tytuł + miniatura), zrzut do `publish/` |
| `blog ... not seen live` | `curl -sI <url>`; wpisz `http` i `checked_at` dopiero po 200 |

Wartości `http`/`pairs` wpisuje rola, która publikuje: bramka sprawdza pliki (zrzut, kolejka, `linkedin.published.json`), a nie stronę YT/bloga.

## Wczesne kontrole w assemble i nocne skrypty (2026-12-09)

- `assemble.py` puszcza w tle, gdy obraz się rysuje: `smooth_check.py --doubled-only` na `rough.mkv` (log `rough_smooth.log`) i preflight dipów `words_check.py mix` (log `words_mix.log`: każde wypowiedziane słowo ≥ 10 dB nad muzyką+sfx). Porażka = stop kolejnych okien, film nie jest składany. Wyłączniki: `VP_ROUGH_SMOOTH=off`, `VP_WORDS_MIX=off`.
- Kontrole po renderze (`run_v4.sh` `post_checks`) idą równolegle; każda porażka nazwana w `render.log`.
- Skrypt nocny robi `mkdir -p <OUT>` przed `run_v4.sh`: run_v4 celowo odmawia brakującego OUT (2dd6301, literówka nie tworzy folderu). 2026-12-08 pełny 2K stanął na braku `out/`. Aktualne skrypty longa: `~/.cache/vp-night/long_2k_only.sh`, `long_dry_then_2k.sh` (poprawione 2026-12-09, kopie `.bak-2026-12-09`).

## Rodzaj materiału: solo albo rozmowa (`content_kind.py`, ADR-0032)

| sytuacja | co zrobić |
|---|---|
| `WARN content_kind: not clear ...` w `render.log` | film poszedł na regułach solo. Rozmowa dwóch osób -> `"podcast": true` w planie, jedna osoba -> `"podcast": false`, potem ponowny przebieg |
| `kind: ... was measured on another version of ...` | nagranie podmienione: `.venv/bin/python content_kind.py <work> <plan>` (nadpisze wpis) |
| `kind: ... is not valid JSON` | przenieś `<work>/content_kind.json` do `~/Dane/_to_delete/<data>/`, potem `content_kind.py` jak wyżej |
| `FAILED content_kind <film>` | przyczyna w `render.log` (ffmpeg bez klatki, zawieszony > 60 s, brak `src`); popraw plik albo wpisz `"podcast"` ręcznie (krok wtedy się pomija) |
| Co system uznał | `content_kind.json` -> `sources[<src>].kind`, `faces` (twarze na klatkę), `clear` |

## Miejsce na dysku przed renderem (`disk_room.py`, 2026-11-23)

- `run_v4.sh` przed `assemble.py` woła `disk_room.py need edl_<film>.json render/<film>`: szacunek = długość cięcia x bitrate
  segmentów ostatniego cięcia (brak pomiaru = 5 MB/s) x 2,2 + 5 GB. Za mało wolnego = `FAILED disk_room <film>` w
  `render/render.log` z obiema liczbami; film nie startuje. Co zrobić: zwolnić miejsce na dysku `render/` albo `prune` niżej.
- Po `DRY_OK` / `DONE` `disk_room.py prune render/<film>` przenosi z `render/<film>/segs` segmenty spoza dwóch ostatnich
  list cięcia (`concat.txt`, `concat.prev.txt`) do `VP_TRASH` (domyślnie `~/_to_delete/<data>-render-cache/<film>/`, z
  `LISTA.txt`). `VP_TRASH` musi być na innym dysku niż `render/` (na tym samym nic nie zwalnia) i mieć miejsce, inaczej
  `WARN disk_room prune` i nic nie przenosi; film zostaje dobry. Segmenty da się odtworzyć: `assemble.py` tnie brakujące.
- Nie obejmuje `render/<film>/pipsegs` ani `chunks` (2026-11-23: 0,3 i 0,8 GB). Przebieg dry ma inne segmenty niż pełny
  render, więc po dwóch dry-runach pełny render tnie swoje od nowa.

## Źródło w okienku obok kółka z Kamilem (`source_window.py`, ADR-0051, 2026-12-11)

| sytuacja | co zrobić |
|---|---|
| Film cytuje stronę | w planie longa `"source_windows": [{"id", "url", "word", "end_word", "label", "marks": [{"text", "word"}]}]`; `python3 source_window.py check plan_long.json` |
| `source_windows: <id>: a card is on screen in its time` | przesuń kartę albo okno (okno nigdy pod kartą ani b-rollem) |
| `FAILED source_window <film>` | strona nie wstała w Chrome (HTTP, timeout 300 s, blokada botów): log w `render/render.log`; inny adres albo zrzut ręczny |
| `FAILED source_window <id> (...): fact not found on the page: <tekst>` | tekstu nie ma na stronie w tym brzmieniu; klip bez zaznaczonego faktu nie idzie do filmu. Popraw `marks[].text` (dokładnie jak na stronie) i nagraj ponownie |
| `source_window <id>: warn zoom not set / consent layers not hidden / no cursor` | strona nagrana, ale bez powiększenia, z banerem albo bez kursora: obejrzyj `sources/<id>.webm`, w razie potrzeby usuń go i nagraj ponownie |
| nagranie strony od nowa | usuń `<work>/sources/<id>.json` (klucz zadania); zmiana słów, tekstu, motywu albo rejestratora robi to sama |
| `assemble: source window <id>: no recording` | `python3 source_window.py record edl_<n>.json` |

## Rekwizyty 3D z Blendera (`gfx/blender_prop.py`, ADR-0037)
- Instalacja: `sudo apt-get install -y blender` (repo Ubuntu, 5.0.1).
- Jedna ikona -> PNG z alfą (~2 s, EEVEE, bez okna): `blender -b -P gfx/blender_prop.py -- node_modules/@phosphor-icons/core/assets/fill/<nazwa>-fill.svg <work>/props/<nazwa>.png "#ff5f57" 700`.
- W scenie: `{"k": "prop", "src": "file:props/<nazwa>.png", "w": 340, "idle": "tilt"}`; PNG leży w katalogu roboczym filmu (dane filmu, nie repo), więc render filmu nie wymaga Blendera, tylko jego przygotowanie.
- Błąd "no curves in": SVG bez ścieżek (zła nazwa ikony / zestaw) — sprawdź plik w `node_modules`.

## Pętla shortów: `run_short.sh` i `accepted.py` (2026-12-05)

Kolejność pracy nad nagraniem (ADR-0038): najpierw shorty (każdy przez `run_short.sh`, Kamil akceptuje), potem long z ich zaakceptowanych scen.
- Uruchom: `systemd-run --user --unit=short-<it> -p MemoryMax=14G --working-directory=<work> bash -c "~/Dane/video-pipeline/run_short.sh . > run.log 2>&1"`.
  Kroki: readiness -> gen -> scene_check -> edl -> accepted -> film_check -> beds -> gfx -> asm -> kontrole renderu; każdy z limitem `STEP_TIMEOUT` (domyślnie 5400 s), wolne
  miejsce >= 8 GB na dysku katalogu roboczego, na końcu `DONE <plik> <w,h> <długość>` albo `FAIL <krok>` + ogon logu.
- Podgląd przed pełnym renderem (NOTES_LOG 122, 123): najpierw `run_short.sh <work> dry` -> `PREVIEW http://127.0.0.1:8790/#s-<id>`: JEDNA strona ze wszystkimi shortami (czekające na górze, tytuł = `review_label` z planu; każdy ma własną stronę z filmem, uwagami i porównaniem z refami; `G` = Git, `T` = uwaga). Serwer: unit `vp-review-hub` (log `~/.cache/vp-review-hub.log`, lista `~/.local/state/vp-review/hub.json`); padł -> następny dry go podniesie albo `python3 review_player.py hub`. Unit tworzy `run_short.sh` (systemd-run, RuntimeMaxSec=7d); hub ze starym kodem (`/hub` code != sha1 review_player.py) jest zatrzymywany i stawiany od nowa. Zepsuty `hub.json` ląduje w `hub.json.broken-<ts>` (lista zaczyna od zera; stare wpisy dopisz `review_player.py add`). Nieczytelna linia inboxa = notatka `INBOX bad<hash>`: odczytaj ją w pliku, popraw albo zamknij pozycją `one_off`. Kamil komentuje na pauzie, potem „Wyślij notatki: popraw”.
- `FAIL busy`, `FAIL copy`, `head_plan`, `short_shots`, `change_gap`, `live: ...` i reszta sprawdzeń shorta: [shorts.md](shorts.md) (po angielsku).
- `run_short.sh`, `run_v4.sh` i `precheck_short.sh` biegną z kopii w `render/` (`freeze.sh`): pierwsza linia podaje jej ścieżkę i commit (`+edits` = zmiany poza commitem). Zmiana w repo działa w następnym biegu.
- Nauka z notatek (NOTES_LOG 124): przycisk wpisuje każdą notatkę raz do `style/kamil_inbox.jsonl`. Każdy `run_short.sh`, także dry (NOTES_LOG 126; notatki wpisane bez przycisku trafiają tu przy następnym dry, a prośby orkiestratora jako linie `"short": "ORCH"`) = `FAIL readiness` z linią `INBOX <id>`, dopóki notatka nie ma pozycji w `style/readiness_kamil.json` z `"inbox": ["<id>"]` i bramką (reguła dla kolejnych shortów: wiersz NOTES_LOG + test failujący na starym przypadku) albo `"one_off": "<czemu to poprawka tylko tego filmu>"` (lista dla Kamila w `docs/PRODUCTION-READINESS.md`). Dry też czeka (do 2026-12-05 szedł dalej: siedem shortów powtórzyło uwagi z dwóch pierwszych). Każda uwaga w `review_notes_short.json` dostaje `"fixed": "<co zmienione>"`, dopiero wtedy pełny `run_short.sh <work>`. `FAIL review_gate` = brak podglądu, brak „Gotowe”, uwaga bez `fixed` albo cięcie inne niż obejrzane (bez uwag).
- `FAIL readiness` (krok 1): bramka uwagi Kamila albo lekcji z refów zniknęła, przestała failować albo wypadła z pętli;
  `python3 readiness.py --check` nazywa pozycję. Nowa uwaga Kamila: wiersz NOTES_LOG -> bramka + test (fail na starym
  przypadku) -> pozycja w `style/readiness_kamil.json` (`gate`, albo `skip` z powodem, albo `defer` + `defer_phase`) ->
  `python3 readiness.py` (pisze `docs/PRODUCTION-READINESS.md`; odrzucone uwagi Kamila są na jego liście na górze).
  Pełna produkcja tylko gdy `python3 readiness.py --phase D` = 0 (ADR-0040).
- Po renderze: `music_check`, `loudness_check` (-14 +-1 LUFS), `head_check` (exit 2 = nic nie zmierzone), `retake_check`,
  `style_diff --plan` (OUT bez `style_ok` z powodem w planie = FAIL).
- `FAIL accepted`: `accepted.log` ma linie `REGRESSION NOTES_LOG <wiersz> (<uwaga Kamila>): <co>`. Popraw `gen.py` (plan/specs)
  albo plik słów (`base.cw.json`, np. koniec słowa sklejonego przez ASR), nie regułę. Reguła zmienia się tylko z nowym wierszem
  NOTES_LOG i słowami Kamila.
- `FAIL film_check` na `short.standalone` (NOTES_LOG 55): `python3 content_review.py <work> short`, potem arkusz
  `content_review_short.md` dostaje subagent ze świeżym kontekstem (tylko ten plik, nie sesja, która cięła shorta); wpisuje
  `__standalone__`: hook, thought, payoff, verdict, why, reader. Każda zmiana cięcia = nowy odczyt (hash słów).
- `FAIL scene_check`: `scene_check.log` linie `CLASH`: przesuń element, skróć tekst, wcześniej wejście / dłuższa karta.
  `short: none of N scenes moves onto one element` (N68): w jednej scenie stop kamery `{"t": .., "on": "<id>"}` albo zoom
  >= 1.1x, push-in zrzutu (`crop` + `crop_at`) albo `big` z `"verb": "grow"`. `under the caption band only loose pieces`
  (K24): pod pasem napisów forma (flow, bars, table, chat, prop), nie same chipy/tagi.
- `FAIL compose_check`, `FAIL card_camera`, and what the newer `CLASH` lines of `scene_check` mean: [drawings.md](drawings.md).
- `FAIL scene_map` (krok wymagany od fazy C; plan bez `scene_map` też failuje; stary katalog roboczy = najpierw `scene_map.json` z myśli nagrania, potem `"scene_map"` w planie): `the words name 'obsidian'` -> oficjalny plik
  logo w katalogu roboczym, `"logos": {"obsidian": "logos/obsidian.svg"}` w planie i element z tym plikiem (img/src/icon)
  w tej myśli, albo `logo_why`; nowa nazwa produktu = wpis w `style/names.json` (pisownie Whispera). `the words state a fact`
  -> zrzut źródła (`source` na panel/post) z `crop` albo ring/tag/arrow/stamp, albo `source: null` + `source_why`.
- **Własne narzędzie = prawdziwy ekran (Kamil 2026-12-14, `own_screen.py`):** gdy mówi o czymś, co sam zrobił („przygotowałem”, „moja
  aplikacja”, „w tym kalkulatorze”), scena nie rysuje tego narzędzia. `python3 own_screen.py need plan_long.json` wypisuje takie myśli ->
  w `source_windows` wpis z `"demo": {allow, address, steps}` zamiast `url` (kroki screen-demo: goto, click, type, highlight…; krok z
  `"word"` trafia na to słowo, nagrywarka sama dopasowuje pauzy) -> myśl dostaje `"screen": "<id okna>"`. Dane klientów: `privacy.blur`.
  Strona wymagająca logowania: Kamil raz uruchamia `screen-demo login <profil> <url>` (`"profile"` = sama nazwa profilu, nigdy ścieżka; każdy `goto` musi leżeć w `allow`, inaczej plan nie przechodzi). Przed pierwszym ujęciem `gfx/page_fit.mjs` mierzy, czy strona mieści się w kadrze. `"screen": null` + `"screen_why"` tylko gdy nie ma
  czego nagrać. Narzędzia, które obiecuje, a którego nie ma, nie rysujemy: budujemy je albo zgłaszamy Kamilowi.
- **Krok researchu danych (Kamil 2026-12-14, `data_research.py`):** gdy mowa wymaga danych (zarobki, średnie, statystyki, „źródła podają”), scena
  nie rysuje ozdobnika. `python3 data_research.py need plan_long.json` wypisuje takie myśli -> researcher czyta liczby U ŹRÓDŁA (min. 2 różne
  serwisy, jedno z próbą: ile ofert / osób) i zapisuje `<work>/data_research.json` (value, what, source, url, period, sample, quote, checked)
  -> myśl dostaje `"data": "<id>"`, a scena pisze każdą liczbę z nazwą źródła. `scene_map.py` blokuje film, gdy myśl nie ma danych albo scena ich
  nie pokazuje; `"data": null` + `"data_why"` tylko gdy słowa jedynie brzmią jak dane.
- **Komentarze pod filmem = strona YouTube (Kamil 2026-12-14, `scene_map.py` `yt_problem`):** gdy mowa o komentarzach pod filmem, jeden z
  elementów myśli to `yt` (strona filmu: tytuł, kanał, pole komentarza, które się wpisuje i wysyła). `FAIL SCENE_MAP … speaks of the comments`
  -> zamień rysunek na element `yt` w tej myśli.
- **„Równocześnie” = dwa ruchy naraz (`scene_map.py` `together_problem`):** gdy słowa mówią „jednocześnie / w tym samym czasie”, dwa ruchy
  elementów tej myśli startują w tym samym momencie. FAIL -> ustaw oba `at` / kroki na to samo słowo.
- **Miękkie przełączenie ekranów (`switches.py`):** `switches.py check edl.json` przed renderem (każda warstwa wchodzi i wychodzi razem, jedno
  przejście na zmianę ekranu), `switches.py frames film.mp4 edl.json` po renderze (żadna warstwa nie wskakuje w jednej klatce). FAIL podaje
  sekundę: popraw `at`/`end` warstw w planie i zbuduj EDL od nowa, nie tnij przejścia.
- **Dźwięk wg natury (`film_check` `sfx_nature`):** każdy ruch rysunku brzmi po swojemu (mapa `sfx` propa albo czasownik aktu), każda
  narysowana scena wydaje min. jeden dźwięk. FAIL nazywa akt bez dźwięku: dopisz go do mapy `sfx` propa.
- **Element sam na karcie (`"cam": "grow"` + `"grow_alone": true`):** `scene_map.py --on-word` przesuwa element na jego słowo i sam włącza
  kadrowanie: samotny element jest duży i na środku, kamera wraca łagodnie, gdy wchodzi następny. `CLASH … near empty` na karcie bez tego
  -> dodaj oba pola albo zacznij kartę później (twarz do tego słowa). Po każdej zmianie cięcia: `gen` -> `--on-word` -> `build_edl` -> `gen`.
  `the words go back` -> flow z `back`, albo `back_why`.
- `FAIL film_check` na `short.hook_lint` z `flat:` (NOTES_LOG 56): hook bez konfliktu; dodaj stratę / „nie” / kontrast,
  pytanie albo „przed -> po”. Słowa: `style/hook_lint.json` `tension`.

## Głos: bez podbijania jakości (NOTES_LOG 121, 2026-12-05)
Mikrofon Kamila sam usuwa szumy: domyślny łańcuch głosu = tylko głośność (`voice_clean.CHAIN`: highpass 70 Hz + loudnorm -14).
`EDL refused (audio: ... boosts a voice the microphone already cleaned)` = w planie `audio` z afftdn / acompressor / agate /
equalizer / deesser / dynaudnorm / anlmdn albo `voice_clean: "dfn"`. Usuń je. Nagranie z surowego mikrofonu (telefon, kamera)
= `"mic_raw": "<dlaczego>"` w planie, wtedy czyszczenie wolno.

## Muzyka z ACE-Step przed publikacją (ADR-0039)
Film z `"music_source": "ace"` w `edl.json` (albo `"source": "ace"` w `render/music_ledger.json`): najpierw prywatny upload i YouTube Studio > Checks (Content ID). Zgłoszenie -> przebuduj podkład z innym `seed`/`caption` albo synth (usuń `music_engine` z planu). Dane treningowe ACE-Step nie są ujawnione, więc sprawdzamy każdy utwór (decyzja Kamila przy publikacji).

## Long: twarde bramki i podkład ACE (ADR-0039, ADR-0040, 2026-12-06)
- Podkład longa (> 600 s) = części po 540 s, ~25 min CPU każda (31-min long ~2 h). Wygeneruj go z wyprzedzeniem we własnej jednostce, poza cgroup sesji:
  `systemd-run --user --unit vp-ace-long -p MemoryMax=20G -p WorkingDirectory=$PWD bash -c '${ACE_HOME:-$HOME/Dane/bakeoff/acestep}/.venv/bin/python music/ace_bed.py ~/.cache/vp-ace-long.wav <sekundy> "<music_engine z planu bez name, JSON>" > ~/.cache/vp-ace-long.log 2>&1'`.
  Części trafiają do `~/.cache/ace-beds` i `make_beds.py` bierze je z cache (klucz nie zależy od długości filmu).
- ACE padł -> `make_beds.py` zatrzymuje film. Napraw ACE; syntezator tylko świadomie na jeden przebieg: `ACE_FALLBACK=synth` (log + `edl.music_source: "synth"`).
- Przed DRY: `python3 film_check.py <work> long; echo rc=$?` musi dać rc 0. Reguły longa nie mają `warn`; pominięcie tylko w `skip` planu z powodem >= `SKIP_MIN` znaków, a pozycje `no_skip` nie dają się pominąć.
- `bible.json` `"screens"`: każde repo / strona / praca, którą nazywa, `{"say": regex, "what"}`; karta web albo zrzut w 5 s od słowa.

## GPU: whisper (Vulkan) i enkoder VAAPI (ADR-0032, `docs/gpu-2026-11-28.md`)

| objaw / potrzeba | co zrobić |
|---|---|
| bramki whispera wolne, w logu brak `whisper_bin: gpu` | `bash install/build_whisper_gpu.sh` (build w `whisper.cpp/build-vulkan`); test 2 s ciszy musi pokazać `using Vulkan0 backend` |
| w logu `whisper_bin: the GPU build failed (...)` | GPU padło, przebieg poszedł na CPU (wynik poprawny, wolniej); do końca procesu zostaje CPU. Na stałe: `VP_WHISPER=cpu` |
| `words_check: ... both again on the CPU` | jedna strona porównania wpadła na CPU: obie liczone ponownie na CPU, nic nie trzeba robić |
| `run_whisper.sh` kończy `FAILED_FILES ...` i exit 1 | wymienione wavy nie mają `.words.json`; log w `<wav>.whisper.log`; ponowne uruchomienie liczy tylko brakujące |
| enkoder obrazu | domyślnie `VP_ENCODER=auto`: h264_vaapi CQP 16 na GPU, gdy `/dev/dri/renderD128` jest dostępny (plik 1,6-2x większy: 1,6x long, 2x short), inaczej libx264 z powodem na stderr; `VP_ENCODER=x264` = sam CPU. Co liczyło: linia `assemble: video encoder ...` w logu; błąd VAAPI = `assemble: the VAAPI encode failed ...` i cały obraz jeszcze raz na libx264 (`... (fallback)`). Skrypty spoza Pythona: `python3 video_enc.py` = wybór jako JSON |
| render szybciej / mniej RAM | `VP_WINDOW_JOBS=N` okien etapu 2 naraz (domyślnie 2 = ~20 GB, ~10 GB na okno; 1 = po kolei, ~9-10 GB, jedyny wariant pod `MemoryMax=16G`; 4 = ~50 GB; limit pamięci daje tylko unit systemd `vp-*` w heavy.slice, `run_v4.sh` wprost nie ma limitu). Szybciej: `powerprofilesctl launch -p performance -r render -- bash run_v4.sh ...` (+15-72 %, profil wraca sam) |
| inny węzeł GPU | `VP_VAAPI_DEVICE=/dev/dri/renderD129` (enkoder); whisper używa urządzenia Vulkan 0 |

## Nowości AI co miesiąc: ścieżka 4 (`news/`, ADR-0050)
- **Kto uruchamia:** zadanie zaplanowane na koncie głównym laptopa, 1. dnia miesiąca, odcinek za poprzedni miesiąc.
  Stan na 2026-12-11: zadanie powstaje po scaleniu tej ścieżki; nazwa `nowosci-ai-monthly`, prompt w katalogu zadań
  zaplanowanych konta głównego (wyłączenie: ta sama lista zadań).
  Kod z własnego czystego checkoutu `~/Dane/vp-news-run` (raz: `git clone <repo> ~/Dane/vp-news-run`; potem przed każdym
  odcinkiem `git pull --ff-only`), nie z checkoutu, w którym pracują
  inne sesje. Kroki: `news/AUTOMAT.md`.
- **Start:** `news/new_episode.sh YYYY-MM` -> folder `~/Dane/nowosci-ai/episodes/YYYY-MM` z `CODE_VERSION`; potem z tego
  folderu `pre_gates.sh YYYY-MM` (B1-B3) i `gates.sh` (G1-G6).
- **Logi:** `gates.log` i pliki `*.log` w folderze odcinka; znaczniki `AWAITING_REVIEW` (czeka na obejrzenie arkuszy) i
  `READY` (film skopiowany do `~/Videos/Nowosci-AI-YYYY-MM.mp4`; poprzednia wersja dostaje dopisek `.prev-<czas>`).
- **Bramka zatrzymała łańcuch (`GATE FAILED` w `gates.log`):** zadanie nie powtarza w kółko; zostawia raport dla Kamila
  (która bramka, ostatnie linie logu) i kończy. Po poprawce: ten sam folder, `gates.sh` od bramki, która padła.
- **Odtworzenie miesiąca:** `git checkout $(cat CODE_VERSION)` w osobnym worktree, potem bramki z folderu odcinka.
- **Historia powtórek:** po publikacji odcinka `month_gate.py record` w jego folderze; bramka miesiąca zatrzymuje
  następny odcinek, gdy rejestr bloków zna miesiąc, którego nie ma w `history.json`.
- **Dane:** `~/Dane/nowosci-ai` jest poza repo i poza gitem; kopia zapasowa tylko taka jak reszty `~/Dane` na laptopie
  (brak osobnej kopii poza laptopem).
