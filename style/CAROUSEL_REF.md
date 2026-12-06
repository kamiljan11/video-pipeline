# Karuzele i posty LinkedIn: rozbiór refów (2026-12-06, roadmap VIDEO 2 krok 3)

Refy: `~/Dane/ref-posts/2026-12-06/` (README.md = lista z liczbami). Zrzut `gfx/li_ref.mjs`, pomiar i pasma
`carousel_ref.py`, pasma w `style/carousel_bands.json` (dane, nie kod). Ref = post z liczbami: obserwujący konta,
reakcje, komentarze, data, i reakcje powyżej typowego posta autora (reguła w pliku pasm). Bez liczb = nie ref.

## Co robią karuzele (dokument PDF), które poszły wyżej niż zwykle u autora

| element | co widać w refach | reguła u nas | gdzie w kodzie |
|---|---|---|---|
| hook (slajd 1) | teza w kilku słowach, największe litery karuzeli, obok obraz (zrzut, ilustracja); "How to (finally) stop writing like an AI" = 8 słów | hook krótki, tytuł największy (do 88 px), rysunek na hooku | pasmo `hook_words` (max), `carousel_gfx.mjs` ART_HOOK_MAX |
| 1 idea / slajd | numerowany krok: słowo kluczowe w tytule ("1. Open **Wikipedia**"), 2-3 krótkie linie ze strzałką, prompt w ramce | slajd `step`: numer + nagłówek + krótka linia + `prompt` w ramce | `carousel_gfx.mjs` typ `step`, pole `prompt` |
| słowa / slajd | ok. 15-25 słów na slajd treści, max ~45 (slajd z gotowym promptem) | w paśmie refów | pasma `words_med` (range), `words_max` (max) |
| obraz | na prawie każdym slajdzie, zajmuje 1/3 do większości slajdu (zrzut ekranu = dowód, że działa); tekst mały, obraz duży | rysunek rysowany od nowa dla każdej idei, tekst przy rysunku max 54 px (hook 88 px), rysunek min 520 px wysokości | pasma `art_med`, `art_slides` (min); `ART_TEXT_MAX`, `ART_MIN_PX`; `repeated_art` (ten sam rysunek 2x = problem) |
| ostatni slajd | jedna prośba: "Repost it to help one person...", "Follow us for more" | jedno wezwanie (Zapisz / Napisz w komentarzu) | `cta_last` (min), ig_check R11 |
| liczba slajdów | 10-13 | w paśmie refów | `slides` (range) |

## Podpis (tekst posta) vs grafika

- Linia 1 = hak sama w sobie (to widać przed "...więcej"): krótka, konkretna obietnica albo wynik. Pasmo `line1_chars` (max).
- Podpis streszcza karuzelę krokami (Ruben: ten sam przepis w 6 krokach w tekście i na slajdach), na końcu zachęta
  i pytanie albo odesłanie do zasobu ("guide linked below"). Pasma `caption_words` (range), `caption_repeat` (max).
- Podpis != scenariusz filmu: zdania pisane na feed (hak, jedna myśl na akapit, pytanie na końcu), słowa i liczby
  tylko te, które padają w filmie (`post_check.number_problems` z `--words`).

## Posty z jedną grafiką

Dwa typy w refach: ściąga (infografika gęsta od słów, 60-260 słów) i porównanie przed/po (zły prompt / lepszy /
najlepszy). Mniej słów niż infografika to nie luka (`words_*` = max dla obrazu); obraz zajmuje dużą część grafiki
(`art_med` min).

## Bramka

`carousel_ref.gate(folder)` liczy te same metryki dla naszego folderu i porównuje z pasmem (p25-p75) w kierunku,
który się liczy. Tryb `calibration` (start): luka = problem w `ig_check.py` / `post_check.py`; po 3 kolejnych
elementach na poziomie refów tryb `maintenance` (luka = ostrzeżenie), spadek wraca do kalibracji (Kamil 2026-12-05).
Ograniczenie: pomiar obrazu z pikseli (kolor tła, ramki słów z OCR); styl, czytelność rysunku i sens zdań ocenia
człowiek na zestawieniu side-by-side (`porownanie/` w folderze wyjściowym).
