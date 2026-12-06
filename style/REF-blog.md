# REF-blog: artykuły blogowe z dowodem zasięgu (2026-12-06)

Źródło i liczby: `~/Dane/ref-blog/2026-12-06/README.md` (20 kandydatów, 11 REF). Dowód = najlepsze zgłoszenie na Hacker
News (punkty, komentarze, data, link) vs mediana innych zgłoszeń tej samej strony; REF = >= 200 pkt i > 1.5 x mediana
z >= 3 innych zgłoszeń (Kamil 2026-12-05: "proof ze quality jest zajebiste", nie same duże konta). Strony firm (Anthropic,
OpenAI) odpadły: ich typowy wpis ma 600-900 pkt, więc pojedynczy hit nie odstaje od normy autora. Nisza: AI, automatyzacja,
solo builder; wszystkie po angielsku (polskie blogi nie pokazują publicznie liczb), więc pasma długości liczą proporcje,
a nie słowa w języku.

Pomiar: `blog_ref.py` (ten sam kod mierzy ref z HTML i nasz `article.json`), pasma p10-p90 w `style/blog_bands.json`.

## Rozbiór (11 REF)

| kąt | co robią refy (mediana, p10-p90) | przykład |
|---|---|---|
| długość | 1457 słów (675-3184) | dbreunig 675, lucumr 3184 |
| sekcje | 4 h2 (3-10), 318 słów na h2 (210-508) | chrisloy 4 h2 po ~420 |
| lead | 51 słów (17-68): ja + problem czytelnika w 1-3 zdaniach, bez "w tym artykule" | jamesshore: "I'll get straight to the point: ..." |
| nagłówki | zwykłe frazy albo pytania ("Why do people do this?", "What I really want"), ostatnia sekcja praktyczna ("How to avoid the AI coding trap", "Try it yourself") | chrisloy, geoffreylitt |
| grafiki | 1.78 na 1000 słów (0-5.98); najmocniejsze poradniki z własnym systemem 4.5-6 (zrzuty, schematy własne) | geoffreylitt 5.98, chrisloy 5.87 |
| akapity | mediana 33 słowa (25-56), najdłuższy 91 (59-170) | |
| listy | 2 (0-6) | harper 6, lucumr 7 |
| CTA | jedno, miękkie, na końcu (newsletter, "Try it yourself", "napisz do mnie"); żadnych wezwań w środku | ben.stolovitz, philschmid |
| zakończenie | 0/11 kończy pytaniem; u nas pytanie zostaje (ADR-0015, decyzja Kamila) -> `fixed` w pasmach | |

## Reguły -> bramki (`blog_ref.py check`, `blog_ready.py`)

| reguła | próg | blokuje |
|---|---|---|
| słowa na sekcję | 210-508 | tak |
| grafiki na 1000 słów | 0-5.98 (dolną granicę trzyma `article_check`: >= 1 obraz na 2 h2) | tak |
| lead | 17-68 słów (`article_check`: <= 80 + cyfra) | tak |
| najdłuższy akapit | <= 170 słów (`article_check` WARN > 80) | tak |
| reszta (długość, h2, listy, mediana akapitu) | pasmo refów | WARN |
| pytanie na końcu | zawsze | tak (`fixed`) |

## Luki i ograniczenia pomiaru

- Byline z datą bywa liczony jako lead (harper: 17), stopka bywa "ostatnim akapitem": dlatego `ends_question` jest `fixed`.
- Przyciski Substacka (`<button>`) nie liczą się jako CTA; CTA z refów opisane ręcznie wyżej.
- Strony renderowane JS albo indeksy (ezyang, bengarcia) < 400 słów -> wypadają z pasm (`MIN_MEASURABLE`).
- Odświeżenie: `blog_ref.py capture` nowych URL-i, potem `bands`; pasma i progi to dane, nie kod.
