# ADR-0038 — Shorts first, the long after them

Data: 2026-12-05 | Status: przyjete (Kamil) | Drzwi: dwukierunkowe | Przeglad: 2027-01-05

**Kontekst:** do tej pory kolejność była long 16:9 -> shorty wycięte z longa (README, RUNBOOK). Kamil 2026-12-05: „zamiast
zaczynać od long video i z long do short, zacznijmy z short, bo wtedy to może być dodatkowa bramka jakości: pracujemy na
mniejszym kontekście, to jakość powinna być lepsza przez ograniczenia i tendencje AI”. Agent montujący 60 s ma cały materiał,
każdą kartę i każdą regułę w jednym oknie; przy longu (10-30 min, 90+ kart) gubi szczegóły, a błędy wychodzą dopiero w renderze.
Pętla shortów 2026-12-05 (VIDEO 2, i1-i5) pokazała, że reguły odkrywane na shorcie (accepted.py, scene_check AIR, jeden poziom
napisów) wchodzą do systemu i potem obowiązują wszędzie.

**Kryteria:** (1) jakość pojedynczej decyzji montażowej; (2) każda zasada odkryta raz działa w całym filmie; (3) koszt.

| Kryterium (waga %) | A: long -> shorty (dotąd) | B: shorty -> long | komentarz |
|---|---|---|---|
| Jakość decyzji (50 %) | 3: duży kontekst, agent gubi szczegóły | 5: 45-60 s na raz, każda klatka sprawdzalna | |
| Zasady przenoszą się (30 %) | 3: short dziedziczy błędy longa | 4: short = bramka, long dziedziczy zaakceptowane fragmenty i reguły | |
| Koszt (20 %) | 4: jeden przebieg | 3: fragmenty longa budowane dwa razy, chyba że long je reużywa | |
| **Suma wazona** | 3.2 | 4.4 | |

**Decyzja:** kolejność pracy nad nagraniem: (1) wybierz myśli na shorty (każda autonomiczna, setup + payoff); (2) zmontuj i
zaakceptuj shorty (run_short.sh: scene_check, accepted.py, Kamil ogląda); (3) dopiero potem long: zaakceptowane sceny shortów
wchodzą do longa jako gotowe fragmenty (ten sam spec, canvas 16:9 albo 9:16 w ramce), a każda reguła dopisana przy shortach
(NOTES_LOG, accepted.py) jest sprawdzana także na longu. Short pełni rolę bramki jakości: fragment longa, który nie przeszedł
jako short, nie jest jeszcze gotowy.

Koszt cykliczny: 0 zł/mies (ten sam sprzęt i subskrypcja; czas: fragmenty longa robione raz jako shorty).

**Konsekwencje:** + mniejszy kontekst na decyzję, szybsze iteracje, reguły rosną od małego; − long trzeba złożyć z gotowych
kawałków (brakuje dziś kroku „scena shortu -> karta longa”: do zbudowania przy pierwszym longu po tej decyzji); fragmenty longa,
które nie są shortem (wstęp, przejścia), nadal robione w longu.
