# 9 Pakowanie -> `out/youtube/*.md`, `thumbs.json`, `out/thumbnails/`

**Misja:** wszystko gotowe do wrzucenia ręką Kamila (nic nie publikujemy sami).

**Głos:** pisz według `style/voice.md` (rytm, jego frazy, `## Zakazane` sprawdza `post_check`) i słowami widzów z `style/audience-language.md`.

**YouTube long** `out/youtube/long.md`:
- `## Tytuły`: tabela `| wariant | kąt | tytuł | znaki | źródło |` A/B/C (do Test & Compare), <= 60 znaków, różne kąty:
  wynik / ciekawość / problem. WARN (`style/title_lint.json`, nie blokuje; dowód każdej listy w `_evidence`): < 35 znaków, brak markera
  obietnicy (cyfra + wynik / jak, od zera, kurs, od podstaw, krok po kroku, w N minut / adresat / ból), „Mój/Moje” bez wyniku i bez
  czasownika efektu (sprzedaje, zastąpił), tytuł-wydarzenie (vlog, Q&A, live, wywiad = temat na post/short), > 1 tytuł z `?`,
  prefiks serii („Odcinek 3:”, „Vlog:”; „Kurs:”/„Tutorial:” są OK), tag marki po `|`. Start = tytuł z niszy, który już działa (kolumna `źródło`: kanał + tytuł), potem nasz kąt.
- `## Fraza kluczowa`: jedna linia, co widz wpisuje w wyszukiwarkę; jej słowo w 3 pierwszych słowach każdego tytułu.
- Obietnica tytułu pada w pierwszych 30 s longa (>= 2 jego słowa treści słychać w otwarciu); nie pada -> zmień tytuł albo otwarcie.
- `## Opis` (`desc_check.py`, limity w `style/platform_limits.json`; 16 twórców, SYNTH2-yt-description): linia 1 = obietnica <= 110 znaków,
  linia 2 = 1 link z etykietą (artykuł lub oferta, KamilJan.com z `utm_`: `python3 utm.py <url> youtube long <film>`), potem 2-4 zdania,
  potem blok `Rozdziały:` W OPISIE (YouTube czyta rozdziały tylko z opisu): od `0:00`, z czasów EDL, >= 3, każdy >= 10 s, część 1
  najpóźniej w 90 s, <= 0,6 rozdz./min; potem zasoby i źródła; na końcu stopka z `style/brand.json` `description_footer`.
  Hashtagi: WARN > 3 (polscy twórcy 3-7), błąd > 7, nigdy w linii 1-2.
- `## Tagi` opcjonalne, <= 500 znaków.
- `## End screen`: który film / playlista (URL albo „playlista …”), ustawiane w Studio; ostatnie 5-20 s longa zostawia na to miejsce.
- `## Przypięty komentarz`: niepusty, <= 1 link, pytanie albo zasób.

**Shorty** `out/youtube/shorts/<id>.md`: `## Tytuł`, `## Opis`: 1-3 linie, <= 50 słów, teza shorta własnymi słowami (nie kopia tytułu),
potem `Pełny film: {{LONG_URL}}` (po publikacji longa: `python3 desc_check.py --fill-long <url longa> out`), 0-2 hashtagi, bez `#shorts`
(0/10 twórców), bez rozdziałów; `## Powiązany film` (long, ustawiany w Studio jako powiązany film).

**Miniatury** (`node gfx/thumbs.mjs thumbs.json out/thumbnails`): >= 2 warianty longa (A/B, najlepiej 3), `big` <= 18 znaków,
różne klatki/emocje i różne słowa; okładka każdego shorta. Bramki feedu: >= 1 wariant BEZ twarzy (liczba, schemat, ekran),
słowa miniatury dopowiadają tytuł (< 50 % wspólnych z każdym tytułem), `big` czytelne przy 320 px (OCR), żadna litera < 12 px
przy 320 (tag 48 px albo bez tagu), nic w prawym dolnym rogu (czas filmu), tekst okładki w y 220-1500.

**Po wgraniu longa** (Kamil 2026-12-08: „na yt miały być testy a/b, sam to miałeś zrobić”), w tym samym kroku co upload, przez
przeglądarkę (Data API tego nie umie): YT Studio -> film -> Testy A/B -> „Tytuł i miniatura”, 3 pary dobrane sensem (miniatura
pasuje do kąta tytułu, nie po literze A/B/C) -> Ustaw test -> Zapisz. Na filmie niepublicznym test czeka („Nieodpowiedni”) i rusza
po publikacji. Potem posty YT (zakładka Posty, ten sam dzień i godzina co LinkedIn, 08:30 Warszawa) i kolejka LinkedIn.
Dowód w raporcie: zrzut raportu testu A/B + lista zaplanowanych postów z datami.
Każdy krok zapisuj od razu do `<out>/publish.json` (format: `publish_check.py`), zrzut testu A/B do `<out>/publish/`.
Koniec pakowania = `python3 film_check.py <work> --out <out> --phase publish` z exit 0 (pozycja `out.published`):
test A/B >= 3 pary, posty YT o godzinach ich postów LinkedIn, kolejka LinkedIn wypełniona, blog na żywo (HTTP 200),
co gdzie idzie wg `style/crosspost.json` (Kamil 2026-12-19): każdy short z `publish.json` › `shorts` ma post wideo w kolejce
LinkedIn w dniu publikacji na YT (nie wcześniej), a blog ma na LinkedIn post-artykuł (karta linku z miniaturą `grafika.png`).
**Każdy short wgrany na YT** (też pojedynczo, skryptem spoza repo): zaraz po uploadzie spec wideo + `queue add`, potem
`python3 crosspost.py short <video_id> <publishAt>` z exit 0. Timer `vp-crosspost-check` (8:00 i 13:00) sprawdza cały kanał.
Tekst pod shortem na LinkedIn = własny, krótki, inny kąt niż post z filmu (nie opowiadaj tej samej historii tymi samymi
słowami): `queue add` odmawia przy >= 10 % wspólnych fraz z postem w kolejce (`style/linkedin.json` › `similar`).

**Gotowe gdy:** `film_check --out` out.youtube (`desc_check.py`), out.titles (`title_check.py`), out.thumbs i out.thumbs_read (`thumb_check.py`) OK.
