# Zrodla szablonow memow z opisami semantycznymi (2026-11-22)

Cel: wybrac baze szablonow memow dla automatycznego montazu (dobor szablonu do mowionego zdania po polsku; podcast o biznesie/AI/pracy). Dzis: 19 recznych szablonow imgflip (pola: mechanizm zartu, role pol tekstu, misfit). Problem: te same memy w kazdym filmie, slabe dopasowanie.

Metoda: kazda pozycja otwarta na zywo 2026-11-22 (WebFetch, curl na publiczne GET, GitHub API). Czego nie dalo sie potwierdzic = UNVERIFIED. Nic nie pobrano poza JSON-ami API i 2 malymi PDF regulaminow; nic nie zainstalowano, zadnych kont.

## 1. Wynik w skrocie

Zadna z przejrzanych baz nie ma gotowego pola "znaczenie / kiedy uzyc" w licencji pozwalajacej na komercyjne uzycie. Bazy z opisami (Know Your Meme) maja regulamin zabraniajacy scrapowania i komercji; akademickie (KYMKB, MITW-KYM) sa tylko do badan i/lub nie sa publikowane. Dlatego rekomendacja to **szkielet z memegen + opisy semantyczne generowane i recenzowane przez nas**, z imgflip jako sygnalem popularnosci.

## 2. Porownanie zrodel

| Zrodlo | URL | Licencja / regulamin | Liczba szablonow | Pola opisowe | Dostep | Swiezosc | Ocena |
|---|---|---|---|---|---|---|---|
| **memegen (jacebrowning)** | https://github.com/jacebrowning/memegen , API https://api.memegen.link/templates/ | Kod: MIT (LICENSE.txt, Copyright 2020 Jace Browning). Regulamin hostowanego API: UNVERIFIED (nie znaleziono). Prawa do obrazow szablonow: UNVERIFIED (MIT dotyczy kodu) | **209** (curl, `len(json)`); 173 z 209 ma `source` = link do KYM; 72 ma `keywords` | `id`, `name`, `lines` (liczba pol), `overlays`, `styles`, `blank`, `example.text` (przykladowy tekst), `source` (KYM), `keywords`; w repo `templates/<id>/config.yml` dodatkowo pozycje pol: `anchor_x/y`, `scale_x/y`, `angle`, `align`, `start/stop`, overlay `center_x/y`, `scale`. **Brak pola znaczenie/opis** (sprawdzone) | JSON GET bez klucza; repo klonowalne; templates/ w repo zawiera obrazy (np. drake: default.png + warianty) | ostatni push 2026-11-20, 1763 gwiazdek (GitHub API) | PRIMARY (szkielet) |
| **imgflip API get_memes** | https://imgflip.com/api | Darmowy endpoint, "high rate limits"; regulamin https://imgflip.com/terms nie opisuje scrapingu ani API; zawiera: "You may not use content from our Services unless you obtain permission from its owner" i zakaz dostepu "using a method other than the interface and the instructions that we provide" | 100 (zywy test: `success true`, 100 pozycji; dokumentacja: liczba/kolejnosc moga sie zmienic) | `id`, `name`, `url`, `width`, `height`, `box_count`, `captions` (szac. liczba podpisow wszech czasow). Brak opisu znaczenia | GET JSON | zywe (sortowane wg uzycia z 30 dni) | sygnal trendu + box_count; nie baza znaczen |
| **ImgFlip575K** | https://github.com/schesa/ImgFlip575K_Dataset | Brak licencji w repo (API GitHub: license null). Tresci to teksty uzytkownikow imgflip | 575 948 memow, top 100 szablonow (README); liczba plikow w dataset/templates UNVERIFIED | szablon: `title`, `template_url`, `alternative_names`, `template_id`, `dimensions`; mem: `boxes` (rzeczywiste teksty pol), `metadata.title`, views, votes | pobranie z repo (rozmiar repo ~78 MB wg API) | ostatni push 2022-11-04 | tylko jako zbior realnych przykladow uzycia (few-shot, kalibracja), nie do redystrybucji |
| **Know Your Meme (KYM)** | https://knowyourmeme.com/terms-of-service | Regulamin (wersja 2014-08-05, Cheezburger): zakaz "robots/spiders/offline readers", zakaz agregowania tresci "whether through an RSS Feed or otherwise", dostep przez API tylko za pisemna zgoda, komercja bez zgody zabroniona (3D, 4H). Wyjatek tylko dla publicznych wyszukiwarek, bez cache/archiwow | tysiace (KYMKB: 5 220 szablonow bazowych) | najbogatsze: about, origin, spread, examples | brak publicznego API (UNVERIFIED, brak oficjalnego); scrapowanie sprzeczne z ToS | zywe | NIE uzywac jako zrodla danych; zostaje link `source` z memegen do recznego przeczytania |
| **KYMKB "A Template Is All You Meme"** | https://arxiv.org/abs/2311.06649 , kod https://github.com/UKPLab/naacl2025-a-template-is-all-you-meme | Kod Apache-2.0; README: tylko cele akademickie; autorzy: "We do not publish data" | 5 220 szablonow, 49 531 przykladow (sekcja 3; abstrakt mowi o ~54 000 - rozbieznosc w samym artykule) | meaning, origin, examples, about (nazwy z artykulu; pelny schemat UNVERIFIED) | brak danych; tylko skrypty scrapujace (Wayback) | 2025 (NAACL) | zrodlo metodyki (CLIP, template-label counter), nie danych |
| **MITW-KYM (HF)** | https://huggingface.co/datasets/sovereigndeveloper/mitw-kym-meme-interpretation | CC BY 4.0 na adnotacje; obrazy: tylko niekomercyjne badania; zakaz trenowania modeli generujacych | 105 wierszy (nie szablony: pojedyncze memy) | about, origin, spread z KYM | HF imagefolder 13,2 MB | rok 2026 w cytowaniu | za maly, licencja wyklucza |
| **MemeCap (EMNLP 2023)** | https://aclanthology.org/2023.emnlp-main.89 , https://github.com/eujhwang/meme-cap | Brak LICENSE w repo (GitHub API: license null); obrazy z r/memes w zewnetrznym Google Drive | 6 384 memow (nie szablonow) | tytul posta, opis literalny obrazu, metafory wizualne, podpis-interpretacja mema | repo: memes-trainval.json, memes-test.json | push 2023-05-27 | uzyteczne jako wzorzec ADNOTACJI (literal vs metafora), nie jako katalog szablonow |
| **CM50 / mtrCLIP** | https://arxiv.org/abs/2501.13851 | artykul CC BY 4.0; licencja danych UNVERIFIED | >33 000 memow na 50 szablonach | opisy obrazu, podpisy, etykiety zabiegow literackich (LVLM); mtrCLIP = retrieval tekst-mem | repo podany: github.com/Seefreem/meme_text_retrieval_p1 (zawartosc UNVERIFIED) | 2025-01 | przyklad retrievalu tekst->mem, 50 klasycznych szablonow |
| **MetaMeme (NAACL SRW 2025)** | https://aclanthology.org/2025.naacl-srw.35 | artykul CC BY 4.0; licencja danych UNVERIFIED | liczby UNVERIFIED (strona abstraktu ich nie podaje; zbiorcze zrodlo wtorne mowi 2 059 szablonow / 274 748 przykladow) | meta-kategoria (struktura perspektywy) | dataset nie podlinkowany | 2025 | ciekawa taksonomia "jak mem komunikuje perspektywe", danych brak |
| **Memotion 1-3** | https://arxiv.org/abs/2303.09892 | UNVERIFIED | po 10 000 memow (M3 hindi-angielski) | sentyment, emocje, humor, sarkazm, ofensywnosc | - | 2020-2023 | niedopasowane: brak szablonow i znaczenia |
| **MemeCraft** | https://arxiv.org/abs/2403.14652 | UNVERIFIED | to system generujacy, nie baza | - | repo Social-AI-Studio (UNVERIFIED) | 2024 | niedopasowane (generacja memow tematycznych SDG) |
| **Polskie serwisy** (kwejk, jbzd, demotywatory, memy.pl) | https://kwejk.pl/regulamin , https://jbzd.com.pl/regulamin | Regulaminy kwejk i JBZD (PDF 2024-10-01) otwarte; to serwisy tresci uzytkownikow (user deklaruje prawa autorskie, p. 5 regulaminu kwejk), serwis nie nabywa praw do memow. Klauzuli o scrapingu nie znaleziono przeszukaniem slow kluczowych (czytalem tylko grep, nie calosc: czesciowo UNVERIFIED). demotywatory.pl: HTTP 403, memy.pl: nie otwarte (UNVERIFIED) | brak katalogu szablonow | brak opisow znaczenia; to gotowe memy, nie szablony | - | zywe | NIE jako baza; ewentualnie inspiracja tematow. Nie znaleziono polskiego datasetu szablonow |

Uwaga o polskich zrodlach: wyszukiwanie nie znalazlo polskiego korpusu/szablonow z opisami (tylko artykul klasyfikacyjny Dolega 2021, https://journals.ur.edu.pl/dydpol/article/view/5310, bez danych). Polskie komentarze prawne: memy z cudzych utworow wymagaja zgody tworcy oryginalu (https://antyweb.pl/czy-robienie-memow-jest-legalne) - to komentarz prasowy, nie porada prawna.

## 3. Ryzyko praw do obrazow

- Szablony to cudze obrazy (kadry z filmow, zdjecia, fan-art). Zadna z baz nie daje licencji na same obrazy: memegen MIT = kod; imgflip: "nie uzywaj tresci bez zgody wlasciciela"; MITW-KYM: obrazy niekomercyjnie.
- Dla filmu na YouTube z monetyzacja: ryzyko Content ID / roszczenia istnieje niezaleznie od zrodla katalogu. Zrodlo katalogu go nie usuwa, tylko metadane.
- Praktyczne ograniczenie ryzyka (do decyzji Kamila, nie porada prawna): preferowac szablony ze zdjec/ilustracji bez wyraznego wlasciciela (memegen oznacza wiele z nich jako ikony internetu), unikac kadrow z filmow/seriali o znanym wlascicielu przy dluzszej ekspozycji, trzymac mem krotko, wlasna grafika (kod) jako zamiennik tam, gdzie fit jest dobry a obraz ryzykowny. Dodac do katalogu pole `risk` (low/med/high) wypelniane recznie.

## 4. Rekomendacja: jedno zrodlo glowne

**memegen (api.memegen.link, repo jacebrowning/memegen) jako szkielet katalogu**, bo: najswiezsze (push 2026-11-20), 209 szablonow, struktura maszynowa (liczba pol, pozycje pol w config.yml), MIT, bez klucza, zapewnia gotowy renderer (mozna tez uzyc samych pozycji pol w naszym renderze), linki `source` do KYM dla recznej weryfikacji znaczenia.

Czego nie ma: opisu znaczenia. To budujemy sami.

### Mapowanie do naszych pol

| Nasze pole | Skad |
|---|---|
| `id`, `name`, `keywords`, `kym_url` | memegen `id`, `name`, `keywords`, `source` |
| `boxes` (liczba) | memegen `lines` (zgodne z imgflip `box_count` jako kontrola krzyzowa dla wspolnych szablonow) |
| `box_geometry` (pozycje, wyrownanie) | memegen `config.yml`: `text[].anchor_x/y`, `scale_x/y`, `align`; `overlay[]` |
| `example_en` | memegen `example.text` |
| `popularity` | imgflip `get_memes`: `captions`, pozycja w top 100 (odswiezac cyklicznie) |
| `joke` (mechanizm zartu), `roles` (rola kazdego pola), `misfit` (kiedy nie uzywac) | generowane: model VLM/LLM dostaje obraz szablonu + nazwe + keywords + `example_en` + (opcjonalnie) 5-10 prawdziwych podpisow z ImgFlip575K jako few-shot; wynik przegladany recznie. Odtwarzamy znaczenie wlasnymi slowami, nie kopiujemy tresci KYM |
| `fits_pl` (3-5 krotkich polskich zdan-sytuacji z biznesu/AI/pracy, kiedy pasuje) | generowane, recenzja czlowieka; to pole jest kluczem do retrievalu po polsku |
| `risk` (prawa do obrazu) | reczne |

Wzorzec adnotacji "literalny opis obrazu vs interpretacja/metafora": MemeCap (opis literalny + metafory wizualne + podpis; https://arxiv.org/abs/2305.13703). Wzorzec bazy szablonow z polami meaning/origin/examples: KYMKB (https://arxiv.org/abs/2311.06649).

Reguly zrodel: KYM tylko czytany recznie przez czlowieka pod linkiem `source` w razie watpliwosci co do znaczenia, bez automatycznego pobierania i bez kopiowania tekstu.

### Dobor po zdaniu (propozycja, nie zweryfikowana w tym researchu)

1. Indeks: dla kazdego szablonu jeden dokument = `joke + fits_pl + roles + keywords`; embedding wielojezyczny (konkretny model UNVERIFIED - wybrac i zmierzyc na naszych zdaniach).
2. Zapytanie: zdanie z transkrypcji (PL) -> top-k (np. 8-10) po podobienstwie.
3. Sedzia LLM: dla top-k ocenia dopasowanie struktury (czy zdanie ma ksztalt zartu: kontrast, eskalacja, wybor A/B?) i wypelnia tekst kazdego pola po polsku; zwraca tez "brak dopasowania" (lepiej bez mema niz na sile).
4. Roznorodnosc: kara za szablony uzyte w ostatnich N filmach i za ten sam szablon dwa razy w filmie (lekarstwo na "te same memy"); `popularity` jako lagodny priorytet, nie dominujacy.
5. Ewaluacja: zestaw 50-100 zdan z naszych odcinkow z recznie wskazanym najlepszym szablonem; metryka recall@k dla retrievalu i zgodnosc sedziego.

Uzasadnienie architektury: te same dwa kroki (retrieval po wspolnej przestrzeni + ocena) stosuje mtrCLIP do retrievalu tekst->mem (https://arxiv.org/abs/2501.13851); KYMKB uzywa CLIP do dopasowan szablonow (https://github.com/UKPLab/naacl2025-a-template-is-all-you-meme). Nasz wariant jest tekstowy (opisy), bo mamy male, kuratorowane N.

## 5. Ryzyka i luki

- 209 szablonow to wiecej niz 19, ale to nadal klasyka anglosaska; wiele ma nieoczywiste pasowanie do polskiego biznesu. Przy zbyt malej pojemnosci mozna doczytac ~100 z imgflip top (czesciowo wspolne z memegen).
- memegen: lista i dostepnosc hostowanego API moga sie zmienic; w produkcji klonowac repo i miec lokalna kopie (obrazy + config.yml).
- Brak potwierdzenia regulaminu hostowanego api.memegen.link i praw do obrazow szablonow (UNVERIFIED): przed komercyjnym uzyciem przeczytac LICENSE/README repo i polityke projektu, a ryzyko Content ID traktowac osobno.
- Opisy generowane modelem moga halucynowac znaczenie mema: wymagana recenzja czlowieka i porownanie z `source` KYM.
- Polskie memy i serwisy: brak katalogu; zostaje zasada, ze poziom humoru liczy sie po polsku w `fits_pl`.

## 6. Zrodla

- https://github.com/jacebrowning/memegen ; https://api.memegen.link/templates/ ; https://api.memegen.link/templates/drake
- https://imgflip.com/api ; https://imgflip.com/terms ; https://api.imgflip.com/get_memes
- https://github.com/schesa/ImgFlip575K_Dataset
- https://knowyourmeme.com/terms-of-service
- https://arxiv.org/abs/2311.06649 ; https://github.com/UKPLab/naacl2025-a-template-is-all-you-meme
- https://huggingface.co/datasets/sovereigndeveloper/mitw-kym-meme-interpretation
- https://aclanthology.org/2023.emnlp-main.89 ; https://github.com/eujhwang/meme-cap
- https://arxiv.org/abs/2501.13851 ; https://aclanthology.org/2025.naacl-srw.35 ; https://arxiv.org/abs/2303.09892 ; https://arxiv.org/abs/2403.14652
- https://kwejk.pl/regulamin ; https://jbzd.com.pl/regulamin
