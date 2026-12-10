# RUNBOOK

## LinkedIn: kolejka i timer (`linkedin.py`, ADR-0009, ADR-0027)

Wszystko na laptopie (`kamil-jan`); token `~/.config/linkedin/token.json`, stan `~/.local/state/vp-linkedin/`.

| sytuacja | co zrobić |
|---|---|
| Włączyć timer (decyzja Kamila) | `systemctl --user link ~/Dane/video-pipeline/deploy/vp-linkedin-run-due.service ~/Dane/video-pipeline/deploy/vp-linkedin-run-due.timer ~/Dane/video-pipeline/deploy/vp-linkedin-failed.service` potem `systemctl --user enable --now vp-linkedin-run-due.timer` |
| Wyłączyć | `systemctl --user disable --now vp-linkedin-run-due.timer` |
| Czy timer chodzi | `systemctl --user list-timers vp-linkedin-run-due.timer`; bez sesji tylko z lingering (`loginctl show-user $USER -p Linger`) |
| Powiadomienie „LinkedIn: post nie wyszedł” | `OnFailure=` przebiegu z exit 1; przyczyna w logach, dalej wiersze niżej |
| Logi | `journalctl --user -u vp-linkedin-run-due.service -n 100`; nieudane przebiegi: `systemctl --user --failed` |
| Co jest w kolejce | `python3 linkedin.py queue list` (stan: `waiting`, `due`, `done`, `late`, `stuck <stan>`) |
| `late` (laptop był wyłączony > 3 h) | nic nie robisz: wychodzi przy najbliższym tiku, kolejne spóźnione co najmniej godzinę po ostatnim poście (`CATCHUP_GAP_H`, w journalu `late, waits`) |
| `stuck unknown`/`stuck pending` | post mógł wyjść: sprawdź profil (Aktywność > Posty). Jest: wpisz `"state": "published"` i URL do `<dir>/linkedin.published.json`. Nie ma: skasuj ten plik; następny tik opublikuje |
| `N failed publish attempts` | przyczyna w journalu (`FAILED ...`); napraw (token, plik, treść), potem `queue remove` + `queue add` (zeruje licznik prób) |
| `approval code is X now, Y when queued` | plik zmienił się po akceptacji (np. ponowny render shorta): nowy dry run, nowe OK Kamila, `queue remove` + `queue add` z nowym kodem |
| Token wygasa (stop 3 dni przed) | `python3 ~/infisical/infisical_bridge.py run --secrets LINKEDIN_CLIENT_ID,LINKEDIN_CLIENT_SECRET -- python3 linkedin_auth.py` (Kamil klika „Zezwól”) |
| Pierwszy komentarz nie wyszedł (exit 1, `FAILED`/`UNKNOWN`) | `FAILED` (np. 404 tuż po poście): ponowienia po 10/30/60 s, potem `run-due` próbuje w kolejnych tikach (3 razy); dalej albo przy `UNKNOWN` (`COMMENT ...` w journalu): sprawdź pod postem, potem `python3 linkedin.py comment <spec> [--checked]` |
| Repo przeniesione / po merge | popraw ścieżkę w `deploy/vp-linkedin-run-due.service` (`WorkingDirectory`, `ExecStart`), `systemctl --user daemon-reload` |

## Posty i karuzele LinkedIn: refy i bramka refów (`carousel_ref.py`, ADR-0042)

- Refy (z liczbami): `node gfx/li_ref.mjs ~/Dane/ref-posts/<data>/raw <url>...` (widok gościa, tylko https LinkedIn, pauza 6 s,
  stop na authwall, rc 1 gdy nic nie zebrane), potem `python3 carousel_ref.py measure <raw>/*/` i
  `python3 carousel_ref.py bands <raw>` -> `style/carousel_bands.json` (min. 5 refów na rodzaj, inaczej rodzaj nie blokuje).
  Ref = >= 300 reakcji i > 1,2 × mediana co najmniej 2 INNYCH zebranych postów autora (zbierz po kilka postów autora).
  Stan 2026-12-06: obraz n=26 (blokuje; typowy post autora z wszystkich zebranych postów, także wideo i tekstowych), dokument n=2 (karuzele tylko ostrzeżenie; brakuje 3 refów z liczbami).
  Ręcznie: `python3 carousel_ref.py diff <folder>` = ta sama bramka co ig_check / post_check.
- Napisy w rysunkach (Kamil 2026-12-06): render (`carousel_gfx.mjs`, `post_gfx.mjs`) staje, gdy `<text>` rysunku wystaje
  z kształtu, na którym leży (dymek, ramka, karta), albo z kadru rysunku (`ART_TEXT_FIT` w `gfx/art_lib.mjs`). Naprawa = większa
  ramka albo mniejszy / krótszy napis, nie wyłączanie bramki.
- Czytelnik bez kontekstu (Kamil 2026-12-06): `python3 cold_read.py units <folder>...` -> napisy dla czytelnika, który nie zna
  filmu (świeży agent albo człowiek), jego werdykty `python3 cold_read.py record <folder> <verdicts.json>` -> `cold_read.json`
  (sha tekstów). Brak, nieaktualny albo „niejasny” = problem w ig_check / post_check.
- Kanały: LinkedIn + YouTube (zakładka Posty); Instagrama nie postujemy (Kamil 2026-12-06), `ig_check` pilnuje tylko slajdów
  karuzeli. Post YouTube = osobny format (ADR-0044): `<folder>/youtube.json` {"text": krótko, ~40 słów, 2 akapity,
  "images": 1-2 z grafika.png / slide_NN.png}, potem `python3 yt_post.py make <folder>...` -> `youtube_post.json` (dokłada
  linię „Cały film: {{LONG_URL}}”; bez youtube.json bierze tekst LinkedIn). Bramka `yt_post.py check [--words <base.cw.json>]`
  (rozjazd ze źródłem, liczby z filmem, hashtagi, link, świeżość kwadratów, limity `style/platform_limits.json`
  "youtube_post", pasma `style/yt_post_bands.json`) jest w `film_check` out.posts. Refy YouTube:
  `python3 yt_ref.py capture ~/Dane/ref-yt-posts/<data> @kanal...` (publiczna zakładka Posty, bez logowania, pauza 4 s)
  -> `python3 yt_ref.py bands ~/Dane/ref-yt-posts/<data>`; najbliższy ref: `python3 yt_ref.py closest <refy> <folder>`.
  `capture` kończy się rc 1, gdy którykolwiek kanał padł (lista na końcu); 429 / 5xx przerywa cały przebieg (nie dobijamy
  się dalej, spróbuj później). `posts.jsonl` = historia pobrań (ponowny capture dopisuje), mierzony jest najnowszy
  `<kanał>/<id>/post.json`. `bands` odmawia zapisu pasma poniżej 5 refów / 4 kanałów (`--force` = świadomie).
  Stan 2026-12-06: 85 refów z 27 kanałów, `mode: calibration` = luka do pasma to problem w bramce (blokuje), pasmo poniżej
  5 refów / 4 kanałów tylko ostrzega. Surowe refy (~270 MB) zostają w `~/Dane/ref-yt-posts/2026-12-06`; w repo jest wynik
  (`style/yt_post_bands.json` z id refów), odtworzenie = ponowny `capture` + `bands`. Obraz na YouTube: `node gfx/post_gfx.mjs --square` / `carousel_gfx.mjs --square` rysują
  kwadrat z tych samych danych (`grafika_1x1.png`, `slide_NN_1x1.png`) tylko gdy rysunek nie wychodzi mniejszy niż w 4:5
  z marginesami; inaczej `yt_post.py make` dokłada marginesy. Publikacja LinkedIn: `linkedin.py check` odmawia, póki w tekście
  albo pierwszym komentarzu jest `{{LONG_URL}}`; najpierw `yt_post.py fill <url> <folder>...` (oba pliki), potem
  `linkedin.py publish` / `queue add` z kodem zatwierdzenia. Posty YouTube: API nie planuje (posts.insert publikuje od razu,
  pilot), więc w YouTube Studio wklejasz ręcznie tekst z `youtube_post.json` i obrazy `yt_NN.png` w kolejności (paczkę
  `GOTOWE/` z `youtube-post/tekst.txt` + `obraz_NN.png` składa skrypt folderu postów filmu, np.
  `~/Dane/social-video2-2026-12-06/make_ready.py`, poza repo). `make` po `fill` zachowuje link.
- Pakiet filmu: posty i karuzele idą do `posts.json` + `out/posts/<id>/` filmu (`film_check.py out`: out.posts, out.instagram,
  opisy YouTube out.youtube_meta); folder roboczy obok pakietu tej bramki nie przechodzi.
- Nasze: karuzela = `carousel.json` (+ `sNN.svg` rysunki, `"art"`, `"prompt"`, `"look": "paper"`) -> `node gfx/carousel_gfx.mjs <dir>`;
  post = `grafika.json` (+ `art.svg`) -> `node gfx/post_gfx.mjs <dir>`. Bramka: `python3 ig_check.py --words <base.cw.json> <folder z karuzelami>`,
  `python3 post_check.py --words <base.cw.json> <post>`; luka do refów = problem w trybie calibration.
- Wyjście z kalibracji: `python3 carousel_ref.py mode <element1> <element2> ... --apply` (kolejność publikacji; 3 z rzędu na poziomie refów).
- Wymaga `tesseract-ocr` + `tesseract-ocr-pol` (pomiar OCR); bez niego bramka w kalibracji = problem.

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
- Podgląd przed pełnym renderem (NOTES_LOG 122, 123): najpierw `run_short.sh <work> dry` -> `PREVIEW http://127.0.0.1:8790/#s-<id>`: JEDNA strona ze wszystkimi shortami (najnowszy na górze, tytuł = `review_label` z planu, każdy z własnym okienkiem notatek, porównanie z refami pod filmem). Serwer: unit `vp-review-hub` (log `~/.cache/vp-review-hub.log`, lista `~/.local/state/vp-review/hub.json`); padł -> następny dry go podniesie albo `python3 review_player.py hub`. Unit tworzy `run_short.sh` (systemd-run, RuntimeMaxSec=7d); hub ze starym kodem (`/hub` code != sha1 review_player.py) jest zatrzymywany i stawiany od nowa. Zepsuty `hub.json` ląduje w `hub.json.broken-<ts>` (lista zaczyna od zera; stare wpisy dopisz `review_player.py add`). Nieczytelna linia inboxa = notatka `INBOX bad<hash>`: odczytaj ją w pliku, popraw albo zamknij pozycją `one_off`. Kamil komentuje na pauzie, potem „Wyślij notatki: popraw”.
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
- `FAIL scene_map` (krok wymagany od fazy C; plan bez `scene_map` też failuje; stary katalog roboczy = najpierw `scene_map.json` z myśli nagrania, potem `"scene_map"` w planie): `the words name 'obsidian'` -> oficjalny plik
  logo w katalogu roboczym, `"logos": {"obsidian": "logos/obsidian.svg"}` w planie i element z tym plikiem (img/src/icon)
  w tej myśli, albo `logo_why`; nowa nazwa produktu = wpis w `style/names.json` (pisownie Whispera). `the words state a fact`
  -> zrzut źródła (`source` na panel/post) z `crop` albo ring/tag/arrow/stamp, albo `source: null` + `source_why`.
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
