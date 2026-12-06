# 11 Artykuł -> `out/blog/<slug>/article.json` (+ obrazki obok)

**Misja:** z filmu szczegółowy artykuł na blog kamiljan.com, który linkuje film na YouTube i daje to, czego film nie mówi
(Kamil 2026-11-07: "raczej szczegółowy, może jakieś dodatkowe rzeczy, których film nie zawiera").

**Głos:** `style/voice.md` (artykuł pisany, więc bez wypełniaczy mowy) i słowa widzów z `style/audience-language.md`.

**Wejście:** `story.json` (części, liczby, blizny), transkrypcja longa (`plan_long.json` -> `words`), grafiki postów
(`out/posts/*/grafika.png`), klatki z filmu, repo z filmu.

**Jak:**
- **Lead (<= 80 słów, z cyfrą):** obietnica + liczba części ("w 5 krokach") + 1 linia wiarygodności z pomiaru + link do filmu
  (`[obejrzyj na YouTube](<url>)`). Nie kopiuje hooka filmu. Film linkowany w leadzie albo w akapicie przed pierwszym H2 (FAIL).
- **Tytuł:** cyfra albo wynik; liczba z tytułu musi paść w filmie (`said_numbers`), ta sama liczba w opisie.
- H2 = część story; minimum 3 H2 (poradnik krokowy: 5). How-to: H2 "Krok N: czasownik obiekt"; gdy lead obiecuje N kroków, sekcji "Krok N" ma być
  dokładnie N. Obrazy (klatki z `stills.py`, grafiki postów): >= 1 na 2 H2 (ostrzeżenie WARN).
- **Zakończenie (FAIL):** po ostatnim H2 lista podsumowania (blok `list`), akapit z linkiem do filmu, a ostatni blok to akapit
  z jednym pytaniem do czytelnika, kończący się `?` (reguła Kamila: posty i artykuły kończą się pytaniem).
- H2 = część story; pod każdą: to, co film mówi, głębiej (kroki, kod, konfiguracja, liczby z pomiaru) + 1 rzecz spoza filmu
  (źródło, kontrprzykład, instrukcja krok po kroku). Każde źródło w `sources` i podlinkowane w tekście `[etykieta](https://...)`.
- Liczba w tekście PL = padła w filmie albo stoi w akapicie z linkiem do źródła (`article_check` to liczy).
- Film: link w leadzie (przed pierwszym H2) i akapit z linkiem w zakończeniu; do publikacji filmu `"youtube": null`.
- PL + EN (strona jest dwujęzyczna; EN >= 60 % długości PL, nie streszczenie). Bez długich myślników i słów "hype".
- Format = typ `Post` strony (comfy-container `src/data/posts.ts`): bloki `p`, `h2` (unikalne `id`), `list`, `code`, `img`
  (plik w folderze artykułu, alt > 20 znaków). Okładka: miniatura longa A albo grafika posta.

**Grafiki (ADR-0043):** najpierw reuse: `art_plan.json` w folderze artykułu, każdy obrazek `from` 1-3 rysunków postów/karuzel
(`<spec>.json#N`), alt PL/EN; `fresh` tylko z `why`. `python3 blog_art.py build <folder>` -> PNG 1600x900 + `art_manifest.json`.

**Wideo przed filmem:** od pierwszego szkicu jeden blok `{"t":"youtube","id":null,"title":…,"poster":"cover.png"}` na język
przed pierwszym H2, a linki do filmu jako `[etykieta](#film)`. `blog_ready.py fill <url>` wpisuje URL wszędzie naraz.

**Struktura vs refy:** `blog_ref.py check` w pasmach `style/blog_bands.json` (słowa na H2, obrazki na 1000 słów, lead,
najdłuższy akapit blokują). Jedna komenda na wszystko: `python3 blog_ready.py status <folder> --words <json>`.

**Sprawdzenie:** `python3 article_check.py out/blog/<slug> --words work/<film>.json` (zasady testów strony + >= 1200 słów PL i >= 3 H2,
poradnik z obietnicą N kroków: >= 1500 słów i N sekcji "Krok N", lead, link do filmu na górze, zakończenie, źródła, liczby, liczba z tytułu w filmie; WARN gęstość obrazów).

**Publikacja przed filmem (Kamil 2026-12-06: "nie musisz czekac mozesz pchac"):** `publish_post.py <folder> --no-video --confirm`
(slot i linki `#film` znikają, tekst zostaje); po filmie `blog_ready.py fill <url>`, `publish_post.py <folder> --update --confirm`,
`blog_ready.py mark`.

**Publikacja z filmem (gdy film już jest):**
`python3 ~/infisical/infisical_bridge.py run --secrets GITHUB_Token -- python3 publish_post.py out/blog/<slug> --confirm`
-> gałąź `blog/<slug>` + PR na kamiljan11/comfy-container. Merge = publikacja (klik Kamila), Vercel wdraża main.

**Gotowe gdy:** `film_check --out` out.article OK.
