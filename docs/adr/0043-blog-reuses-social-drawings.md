# ADR-0043 — The blog article re-uses the post and carousel drawings, measures itself against refs with proof of reach, and carries the long's video slot from the first draft

Data: 2026-12-06 | Status: przyjete (agent, polecenie Kamila) | Drzwi: dwukierunkowe | Przeglad: 2027-01-06

Numer 0042 jest zajety przez ADR-0042 carousel ref gate na rownoleglej galezi `claude/posts-carousels-149685` (wchodzi przy wspolnym mergu).

**Kontekst:** Kamil 2026-12-06: "do niego mozesz sobie dopasowac te tresci obrazkowe ktore ci produkuja posty i karuzele
tylko w formacie bardziej blogowym dzieki czemu nie trzeba wymyslac bedzie od zera wszystkiego a bedzie mozna reusowac
(to tez wazny update w systemie)", earlier "pamietaj zeby blog dostal tez embedded video (pokaja sie to jak juz longa
zakceptujemy i go wrzucimy)" and "proof ze quality jest zajebiste". Before: `article_check` knew the site format and our
voice rules, but pictures were drawn or picked by hand per article, nothing compared structure with blogs that proved
themselves, and the film link could only be written once the film was on YouTube.

**Kryteria:** (1) no drawing made twice for the same film (25 %); (2) a blog picture never shows slide text cut out of its
context (20 %); (3) structure judged against refs with numbers, not taste (20 %); (4) the article can be written and
published before the film without a hole the reader sees (25 %); (5) small cost per article (10 %).

| Kryterium (waga %) | A: screenshot the slides | B: re-use the slide's pure drawing (`art`) on a 16:9 paper, plan + manifest | C: draw every blog picture fresh |
|---|---|---|---|
| No double work (25 %) | 5 | 5: `art_plan.json` names `k1#3`, `p4` … | 1 |
| No burnt-in slide text (20 %) | 1: titles and counters inside | 5: the carousel `art` is drawing only (art_lib sanitizer mirrored in `blog_art.art_problems`) | 5 |
| Refs with numbers (20 %) | 3 | 4: `blog_ref.py` bands from 11 refs (HN points > 1.5x the site median) | 4 |
| Before-film publish (25 %) | 3 | 5: `youtube` slot block (id null) + `[label](#film)` links; `publish_post --no-video` drops both, `--update` fills | 3 |
| Cost (10 %) | 5 | 4: inkscape raster, 1-3 drawings per picture | 1 |
| **Suma wazona** | 3.25 | 4.7 | 2.85 |

**Decyzja:** B.
- `blog_art.py build <folder>`: `art_plan.json` lists pictures; each is `from` 1-3 social drawings (`<spec>.json#N`, the
  carousel slide's `art` or the post's `art.svg`) laid side by side on the theme's paper at 1600x900, alt PL/EN from the
  plan (carousel `caption.json` alt as the default), or `fresh` with a `why` (>= 20 chars). `art_manifest.json` records
  origin, sources with sha256. `blog_art.check` fails an `img` without a manifest entry, a short alt, a portrait picture, a
  fresh one without why, or a source drawing that changed after the build.
- `blog_ref.py`: refs only with proof (Hacker News points, comments, date, URL, and the site's other submissions); bands
  p10-p90 in `style/blog_bands.json` (data, not code); blocking: words per h2, pictures per 1000 words, lead words, the
  longest paragraph; `ends_question` fixed by ADR-0015 although 0/11 refs do it. Rozbiór: `style/REF-blog.md`.
- `blog_ready.py status|fill|mark`: every gate in one list; exactly one `youtube` slot per language; `"status": "ready"`
  only with all gates green and the slot filled (`article_check` also fails a ready article without the long's URL).
- Publishing before the film: `publish_post.py --no-video` (slot and `(#film)` links dropped, labels stay as plain text);
  after `blog_ready.py fill <url>`: `publish_post.py --update` replaces the entry on branch `blog/<slug>-video`. Merge stays
  Kamil's phrase.

**Metryka:** pasma mierza podobienstwo struktury do refow z dowodem zasiegu, nie wynik u naszego czytelnika. Wlasnej
metryki po publikacji (wejscia, czas czytania, kontakt) ten ADR nie wprowadza; to osobna decyzja, gdy beda 3 artykuly.

**Koszt cykliczny:** per article one `art_plan.json` (~10 lines) and an inkscape build (~10 s); bands refreshed by
`blog_ref.py capture` + `bands` when the niche changes.

**Odrzucone:** A (slide screenshots carry slide titles and page counters into an article that says the same in prose);
C (Kamil: "nie trzeba wymyslac bedzie od zera wszystkiego"). Fresh drawings stay allowed with a reason, e.g. a summary
picture no carousel has.
