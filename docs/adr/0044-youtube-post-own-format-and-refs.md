# ADR-0044: YouTube post = a format of its own, with its own refs, bands and gate

Data: 2026-12-06 | Status: przyjete (Kamil 2026-12-06, via orkiestrator) | Drzwi: dwukierunkowe | Przeglad: 2027-01-06
Zastępuje część tekstową ADR-0043 (jeden tekst dla obu kanałów); kwadraty i `fill` z ADR-0043 zostają.

**Kontekst:** Kamil 2026-12-06: "posty i karuzele (osobno format na yt i linkedin) - po tym aktualizujemy w systemie".
LinkedIn miał refy z dowodem zasięgu i pasma (ADR-0042), YouTube tylko limity platformy. Pomiar: `yt_ref.py` zebrał 326
postów z zakładki Posty 46 kanałów (AI, tech, edukacja, PL i EN, widok publiczny bez logowania); 85 postów z obrazem ma dowód
zasięgu z 27 kanałów. Mediana 41 słów (p75 84), 2 akapity (p75 3), 1 obraz (p75 2), 0 hashtagów. Nasze 9 tekstów LinkedIn
(88-128 słów, 6-7 akapitów, karuzele 7-9 obrazów) wypadały z pasma w każdym elemencie.

**Decyzja:** `<item>/youtube.json` {"text", "images": [grafika.png | slide_NN.png]} = własne źródło posta YouTube (te same
myśli i liczby co film, krótko, 1-2 obrazy; linię z linkiem do filmu dokłada `yt_post.py make`). Bez tego pliku `make`
wyprowadza post z LinkedIn jak dotąd, a bramka pasm pokazuje, gdzie odstaje. `yt_post.check` sprawdza rozjazd ze źródłem,
liczby z filmem (`--words`, `film_check` out.posts), świeżość kwadratów i pasma `style/yt_post_bands.json`
(`python3 yt_ref.py bands`); pasmo blokuje od 5 refów i 4 kanałów (te same progi co karuzele), inaczej ostrzega.

**Odrzucone:** ten sam tekst co LinkedIn (wszystkie 9 poza pasmem, 2x dłuższe niż p75); wszystkie slajdy karuzeli w poście
YouTube (refy: 1-2 obrazy, część kont przyjmuje tylko 5); refy przez przeglądarkę z logowaniem (strona publiczna wystarcza,
zero kont i cookies).

**Ryzyko:** jedna strona kanału = ~10 najnowszych postów, więc mediana kanału jest z małej próby; dowód zasięgu = lajki
(YouTube nie pokazuje wyświetleń postu). Duże kanały (Google DeepMind, MrBeast) dominują "najbliższy ref"; próg LIKES_MIN
100 i LIFT 1,2 to [PROP]. Własny tekst YouTube kosztuje tokeny raz na element (krótki, z istniejących zdań).

**Metryka i przegląd (2027-01-06):** lajki + komentarze postów YouTube VIDEO 2 (Studio > Posty) vs mediana pasma (refy po
skali kanału) i vs te same elementy na LinkedIn; po 9 elementach decyzja: zostaje osobny tekst, wraca wspólny albo zmiana pasma.

**Koszt cykliczny:** `yt_ref.py capture` + `bands` raz na kwartał (minuty, 0 tokenów, ~270 MB obrazów w `~/Dane/ref-yt-posts`);
per element jeden krótki `youtube.json`.
