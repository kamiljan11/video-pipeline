# Cytat na dole (maxim) w longu: kiedy tak, kiedy nie

Kamil, 2026-12-14:
- „wywalmy calkowicie te logike z tymi napisami za glowa ... tylko sensowne mocne wnioski zlote mysli itp pisz pode mna w formie cytatu jak kiedys”
- „tutaj np jest jakis cytat na kartce napisany i nie mozemy go zamienic na ten pod nami bo by wprowadzil chaos”
- „upewnic ze rozumiemy dokladnie kiedy co na empirycznych przykladach”

Bramki: `long.no_behind` (żadnego tekstu za głową) i `long.maxim_quotes` (≥ 2 cytaty, pisane na jego słowach, odstęp ≥ 90 s,
żadna inna karta w tym czasie). Karta: `"type": "maxim"`, `"at"` = start każdego słowa od pierwszego. Typ maxim: ciemny
gradient na dole, tekst pisany literami, gdy go mówi (gfx/maxim_lib.mjs), słowa w `*gwiazdkach*` z akcentem i zakreślaczem.

## Reguła (wszystkie warunki naraz)

1. **Teza, nie przykład.** Zdanie jest prawdziwe także poza przykładem z filmu, ma sens bez kontekstu.
2. **Wniosek.** Zamyka argument; często zaczyna się od „Dlatego”, „wniosek jest prosty” albo stoi tuż przed nową częścią.
3. **Krótkie.** Do 12 słów pisanych (wiodące „No i”, „Dlatego”, „Więc” można pominąć w tekście, ale `at` liczy się od pierwszego pokazanego słowa).
4. **Na jego twarzy.** W tym czasie (od pierwszego słowa do końca czytania, +1,5 s po ostatniej literze) nie ma żadnej innej karty.
   Myśl już narysowana na ekranie zostaje na ekranie: nie zamieniamy jej na cytat (Kamil 8:44, cytat na kartce ze schowkiem).
5. **Rzadko.** ≥ 90 s odstępu; w 20-minutowym longu 2-4 cytaty.
6. **Słowa nagrania bez retake'u w środku.** Czasy słów z whispera muszą trafiać w mowę (`at`); zdanie z powtórką w środku nie jest cytatem, dopóki whisper go nie rozbije.

## Nie są cytatem

przykład albo założenie · historia z życia · pytanie i przejście · polecenie dla widza (CTA) · liczba, która jest odpowiedzią
(to karta liczby) · asekuracja („myślę, że…”).

Wniosek z przeglądu: najmocniejsze tezy zwykle mają już swoją scenę. Cytat na dole bierze tezę, która wypada na twarzy,
bez rysunku; nie zabiera zdań scenom.
