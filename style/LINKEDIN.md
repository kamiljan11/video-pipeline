# Post na LinkedIn z filmu: jak napisać `linkedin.json`

Decyzja i źródła: `docs/adr/0009-linkedin-document-posts.md`. Twarde limity sprawdza `python3 linkedin.py check` (`style/linkedin.json`);
ten plik mówi, co w nich napisać. Pisze sesja Claude Code z transkrypcji filmu (`*.cw.json` albo `out/youtube_metadata.md`).

## Źródło
- Tylko to, co Kamil mówi w filmie. Liczba, nazwa, cytat = musi paść w nagraniu albo w materiałach filmu. Zero dopisanych faktów.
- Bez nazw klientów, firm i osób z nagrania, chyba że Kamil mówi je w filmie publicznie i na to pozwala: post jest publiczny,
  a tekst piszę ja (model), nie Kamil.
- Jedna myśl na post: ta, która w filmie ma najmocniejszy dowód (liczba, własna porażka, konkretny przykład).

## Tekst posta (`text`)
- 1. linia = hak, sam w sobie zdanie (≤ 150 znaków): liczba, przyznanie się albo kontrast. Bez „W dzisiejszym poście…”.
- 2. linia dopowiada hak; obie razem ≤ 210 znaków (tyle widać przed „…więcej”).
- Krótkie akapity (1–3 zdania), pusta linia między nimi. Ton jak w filmie: pierwsza osoba, rzeczowo, bez przechwałek.
- Na końcu jedno pytanie do czytelnika (komentarze) i zdanie, że slajdy są w dokumencie, a cały film w pierwszym komentarzu.
- Bez linków w treści (link = `first_comment`), bez półpauz i myślników (przecinek, dwukropek, kropka), bez emoji na start.
- 600–3000 znaków; najlepiej 900–1500.
- `hashtags`: 3–5 słów bez `#` (np. `["AI", "automatyzacja", "MŚP"]`), skrypt dopisze je na końcu jako prawdziwe hashtagi.
- Znaki `( ) [ ] # * _ @ < > | { } ~ \` w tekście są OK: skrypt je escapuje (inaczej LinkedIn odrzuci albo zepsuje post).

## Pierwszy komentarz (`first_comment`, wymagany)
- Link do filmu na YouTube + jedno zdanie, co tam jest więcej. Do 1250 znaków. Tekst posta odsyła do niego, więc bez niego `check` stoi.

## Short (post wideo) i artykuł
- Short: własny tekst, krótki (300-500 znaków), inny kąt niż post z tego samego filmu: pytanie do czytelnika, jedno zdanie o
  tym, co jest w shorcie, bez opowiadania historii od nowa (wideo ją opowiada). `queue add` odmawia przy >= 10 % wspólnych fraz
  z innym postem w kolejce. `first_comment`: link do longa i link do shorta, każdy w osobnej linii.
- Artykuł: `"article": {"url": adres bloga, "title", "description"}` + `grafika.png` jako miniatura; kolejka jak każdy post.

## Karuzela (`carousel`)
- `title`: nazwa dokumentu widoczna na LinkedIn (≤ 100 znaków), zwykle tytuł filmu.
- 5–12 slajdów: `cover` -> `point` × N -> `end`. Jeden slajd = jedna myśl, którą da się przeczytać w 3 sekundy.
- `cover`: `title` = hak (≤ 70 znaków), `sub` = obietnica (co czytelnik z tego weźmie). Opcjonalnie `photo` (kadr z filmu, .jpg/.png,
  ścieżka względem specu) = twarz w kółku.
- `point`: numer dokłada się sam; `title` = zasada w rozkazie albo stwierdzeniu, `body` ≤ 220 znaków = dowód lub przykład z filmu.
- `end`: wezwanie (film w komentarzu, pytanie). Tekst za długi na slajd = `render` stoi z nazwą slajdu: skróć, nie zmniejszaj fontu.
- Kolory: `theme.json` obok specu (jak w kartach), np. `{"theme": "cetus"}`.

## Kolejność
```bash
python3 linkedin.py check   <dir>/linkedin.json
python3 linkedin.py render  <dir>/linkedin.json      # obejrzyj PDF: pdftoppm -r 40 -png <dir>/linkedin.pdf <dir>/podglad
python3 linkedin.py publish <dir>/linkedin.json      # dry run: autor, token, tekst
# STOP: pokaż Kamilowi tekst z dry runu + PDF; --publish dopiero po jego OK (publiczny post w jego imieniu)
python3 linkedin.py publish <dir>/linkedin.json --publish --approve <kod z dry runu>
python3 linkedin.py comment <dir>/linkedin.json      # tylko gdy publish skończył się „first comment: FAILED/UNKNOWN”
```
Nieudany publish: komunikat mówi, czy post mógł wyjść (`state: unknown` w `linkedin.published.json`) czy na pewno nie (plik znika).
