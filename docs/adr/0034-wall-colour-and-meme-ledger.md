# ADR-0034 — Stały kolor pokoju (ściana jako wzorzec) i rejestr memów między filmami

Data: 2026-11-22 | Status: przyjęte | Drzwi: dwukierunkowe | Przegląd: po pełnym renderze podcastu Dworak

**Kontekst:**
- Kamil: „tutaj sie paleta barw zmienia to blad 2:02”, „barwy kolorow tez powinienes pilnowac ujednolicona”. Pomiar na
  nagraniu Dworak (S25 Ultra): telefon sam zmienia ekspozycję (ściana 151 -> 156 szarości w 1,5 s) i balans bieli
  (R/B 1,044 -> 1,035 -> 1,041), choć w pokoju nic się nie zmienia. Cięcie szerokie -> pojedyncze daje skok koloru.
- Kamil: „memy bez sensu wybierasz te same memy ciagle... i tez nie pasuja”. Katalog `style/memes.json` ma 19 szablonów,
  nic nie pamiętało, co pokazały ostatnie filmy.

**Decyzja:**
1. `color_ref.py` (w `run_v4.sh` po `content_kind`, przed `build_edl`): pudełko ściany (`style/color_ref.json` `box`,
   ułamki kadru, domyślnie górne 12 %) czytane 5x/s przez całe nagranie, mediana 1 s + średnia; wzorzec = mediana ściany
   w oknie 60 s (`ref_s`: powolne światło dnia zostaje, skoki telefonu znikają); jeden mnożnik ekspozycji (±12 %) razy
   balans bieli na kanał (±4 %). Poprawka po dry5: obcinanie na kanał przesuwało barwę na 2:02 (G, B na -12 %, R nie). `assemble.py` nakłada je kawałek po kawałku (`sendcmd` + `colorchannelmixer` co 0,2 s).
   Wynik w `<work>/color_ref.json`, klucz = nagranie (rozmiar, mtime) + ustawienia.
2. Zabezpieczenia: pudełko, w którym coś się rusza (mediana zmiany > 4 szarości po odjęciu średniej), daje `off` i obraz
   bez korekty; plan może ustawić własne `"color_ref": {"box": [...]}` (inny pokój) albo `false`; `plan.src` z protokołem
   ffmpeg (`concat:` itp.) = odmowa (ADR-0006).
3. `meme_ledger.py`: `build_edl.py` zapisuje szablony memów filmu do `render/meme_ledger.json` (lokalny, poza gitem, jak
   `music_ledger.json`); `film_check` `meme_fresh` odrzuca szablon dwa razy w filmie albo z 3 ostatnich filmów (film =
   folder pracy: long i shorty jednego nagrania mogą dzielić szablon). Niepasujący szablon (`change_my_mind` w Dworak)
   wycina karta przeglądu (`cards/review_1.json`, verdict `cut`).

**Koszt cykliczny:** pomiar ściany = jeden dekod całego nagrania w 64x36 (~20-40 min na 28 GB 4K, raz na nagranie,
potem cache); w renderze `colorchannelmixer` na kawałek (pomijalny przy ultrafast). Rejestr memów: 0.

**Odrzucone:** stała korekta jednym mnożnikiem na film (dryf w środku zostaje); dopasowanie histogramu klatka do klatki
(pompuje przy ruchu ludzi); wyłączenie auto-ekspozycji w telefonie (tego nagrania nie naprawi, zostaje jako rada do
nagrywania). Pełna baza memów (memegen, ~200 szablonów, wybór przez opis + sędzia) = osobne zadanie
(`research/MEME-SOURCES-2026-11-22.md`); ten ADR tylko zatrzymuje powtórki.

**Rollback:** plan `"color_ref": false` albo krok `color_ref.py` w `run_v4.sh` (jedna linia; bez `color_ref.json`
`assemble.py` renderuje jak dotąd); `meme_fresh` w checklist.

## Update 2026-11-23: exposure from the faces

Kamil at 2:01 of dry6: "moja twarz teraz jest bardziej naturalna a wczesniej ... szara". Measured on the source: the phone
(HLG) brightened the faces +16.8 grey for 25 s while the wall moved +8 %; held by the wall, +9.7 stayed on the face.
Decision: `style/color_ref.json` `"expo": "faces"` takes the exposure factor from the middle of both faces (boxes from
`podcast_spk.json`, a second decode at 256x144 read frame by frame), the white balance stays on the wall. Result on the
same 25 s: +4.8. The face boxes are part of the cache key. No boxes (not a podcast) or boxes that cover no read: the wall,
with a WARN; `resolved()` keys that the same way in `main()` and `current()`.
