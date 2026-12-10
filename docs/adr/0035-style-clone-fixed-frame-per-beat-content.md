# ADR-0035 — Style clone: fixed frame per brand, screen content drawn per beat, checked by numbers

Data: 2026-12-01 | Status: proponowane | Drzwi: dwukierunkowe | Przegląd: po 3 testowych shortach z longa kamiljan.com (sobota 2026-12-06 albo kiedy Kamil da nagranie)

**Kontekst:**
- Kamil: „w naszym systemie sie powtarzaja te rzeczy co sa rysowane jest kilka mozliwosci na krzyz”, „rama jest podobna typy
  ekranow itp ale calosc jest unikatowo rysowana dla kazdego”, „to musi dzialac jakos unikatowo dla kazdego filmu”.
- Planer wybiera z krótkiego menu elementów (`gfx/scene_lib.mjs` KINDS, jeden toon), więc ekrany się powtarzają (dry8: 2 typy ekranów).
- Pomiar 80-119 shortów z 12 kanałów referencyjnych (raporty C1-C7 poza gitem, plan `docs/designs/2026-12-01-style-clone-plan.md`):
  87 % ekranów shorta nie ma bliźniaka układu w innym shorcie kanału (C4); w kanale rysowanym 0,3 % klatek powtarza się między
  filmami vs 16 % w obrębie filmu (C6); powtarza się zestaw (karta, ekran końcowy, maskotka), nie obraz.

**Decyzja:**
1. Rama stała per marka (dane, nie kod): `style/themes/<marka>.json`, `docs/designs/house-style.md` (siatka, kafel twarzy, akcent i
   jego miejsca, kształt karty, fonty, tokeny ruchu, napisy, dźwięki). Nowy motyw `kamiljan.json` z CSS strony.
2. Treść każdego ekranu nowa: na film „biblia filmu” (świat, rekwizyty, metafory tematu), na beat (1-2 s mowy) nowy obiekt albo nowy
   stan sceny. Typy ekranów (19, C4) to ramy, nie gotowa treść. Typ wybiera treść zdania (lista -> deck, liczba -> licznik, cytat -> karta cytatu…).
3. Klon sprawdzany liczbami, nie gustem: `style_measure.py` (układ + tempo vs pasmo referencyjne) i kolejne mierniki z planu (powtórki
   między ekranami i filmami, dosłowność, rozrzut typów, paleta, opóźnienie do słowa); na końcu Kamil ogląda lokalnie.

**Koszt cykliczny:** `style_measure.py` ~1 s na 30 s filmu, dekod całego shorta w 108x192 do RAM (limit 180 s). Generowanie treści per
beat kosztuje tokeny modelu na każdy film (więcej niż wybór z menu); sędzia dosłowności i ślepy widz = agent na short (do oceny po sobocie).

**Odrzucone:** dalej menu gotowych elementów (powtórki, „nuda”); kukiełki z rysowanymi częściami (najdroższe, przeczy unikatowości
per film, C6); płatne klipy AI (Kamil 2026-11-07); gotowy kit ctskool/claude-edit jako zależność (świeże repo, instalator przez potok,
część GPL; tylko pomysły, VET poza gitem); ocena „na oko” bez pasm.

**Rollback:** motyw i house-style to dane; `style_measure.py` to osobne narzędzie bez wpływu na render. Generowanie per beat wejdzie
za flagą planu, stare menu KINDS zostaje do czasu przeglądu.
