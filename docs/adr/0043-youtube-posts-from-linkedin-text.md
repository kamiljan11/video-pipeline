# ADR-0043: YouTube posts from the LinkedIn text, square pictures from the same data (text part replaced by ADR-0044)

Data: 2026-12-06 | Status: przyjete (Kamil 2026-12-06, sesja postów VIDEO 2) | Drzwi: dwukierunkowe | Przeglad: 2027-01-06

**Kontekst:** Kamil 2026-12-06: "my na instagram nie postujemy, my postujemy na linkedin i youtube", one format for both,
and the second format must not cost a second set of tokens ("rysunki są te same, po prostu rozstawienie może być trochę
bardziej dopasowane do formatu"). LinkedIn shows 4:5 best (refs: 61 of 141 pictures); the YouTube "Posts" tab shows
square pictures (YouTube Help "Create a post"). The YouTube Data API `posts.insert` publishes at once, cannot schedule,
and is limited to pilot partners (developers.google.com, read 2026-12-06).

**Decyzja:** one text source, `linkedin.json`. `yt_post.py make` writes `youtube_post.json` (the same words; the
"link w komentarzu" line becomes the film link; no hashtags) and `yt_NN.png`. Pictures: the renderers draw a square from
the same data (`--square`, `gfx/square_lib.mjs`) and keep it only when the drawing covers at least its share in the 4:5
page padded to a square; otherwise the 4:5 page is padded with its own background. A carousel uses one form for all
slides. `{{LONG_URL}}` stays until the film is public; `yt_post.py fill` fills both files, `linkedin.py` refuses any
placeholder. YouTube posts are pasted by hand in Studio (scheduling there), LinkedIn goes through `linkedin.py queue`.

**Odrzucone:** a second hand-made layout per platform (tokens and drift); cropping 4:5 to 1:1 (cuts the drawing or the
text); one square format for both (LinkedIn feed loses ~20 % height on a phone); `posts.insert` (no scheduling, pilot).

**Ryzyko:** wide drawings (~1.6:1) lose in a square: on VIDEO 2 all 9 items went out padded (31 of 34 pictures), so the
square code earns its keep only on text-only or taller drawings; review this when the next film's posts are measured.
A forum answer says some accounts can post only 5 images, a carousel has 7-9: `yt_post.py check` warns above 5.

**Metryka i przegląd (2027-01-06):** reakcje + komentarze postów YouTube vs te same elementy na LinkedIn (YouTube
Studio > Posty, LinkedIn statystyki posta), po 9 elementach VIDEO 2. Kanał zostaje, gdy post YouTube zbiera >= 1/4 ([PROP], próg do decyzji Kamila)
interakcji LinkedIn; kod kwadratu zostaje, gdy w kolejnym filmie wygra choć jeden element, inaczej idzie do usunięcia.

**Koszt cykliczny:** per post: `yt_post.py make` (seconds, no tokens) and one manual paste in YouTube Studio.
