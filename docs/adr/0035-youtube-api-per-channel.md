# ADR-0035 — Wysyłka na YouTube przez API, jeden profil na kanał

Data: 2026-11-29 | Status: proponowane (kod gotowy, konta i zgody czekają na Kamila/Arka) | Drzwi: dwukierunkowe | Przegląd: 2027-02-28

**Kontekst:** Kamil (2026-11-29): „ogarnąć API YouTube dla Arkadiusza, żeby to, co robimy, można było puszczać przez API”.
Dotychczas wysyłkę robiły trzy skrypty poza repo (`youtube/yt_*.py`, katalog w `.git/info/exclude`) na sztywno pod kanał Kamila:
`--expect kamiljan11`, `~/.config/youtube-upload`, w docstringu numer projektu GCP. Nie dało się ich opublikować (repo jest publiczne)
ani skierować na kanał Arka (Dylematy).

**Decyzja:**
1. Kanał = profil z danymi w `style/youtube_channels.json`: oczekiwany handle (i po pierwszym logowaniu `expected_channel_id`),
   NAZWY zmiennych środowiskowych z sekretami, język, kategoria, domyślne `selfDeclaredMadeForKids` i `containsSyntheticMedia`,
   nazwane playlisty. Nowy kanał = nowy obiekt w JSON, bez zmian w kodzie (Parnas: to, co się zmienia najczęściej, siedzi w danych).
2. `yt_publish.py` — jeden moduł, tylko biblioteka standardowa (`urllib`), bez `google-api-python-client`. Powód: CI instaluje wyłącznie
   `requirements.txt`; nowa zależność = wpis w manifeście i nowa powierzchnia ataku, a używamy 6 wywołań REST. HTTP wstrzykiwane, więc testy są bez sieci.
3. Bezpieczeństwo wysyłki: domyślnie `privacyStatus=private`; `upload` bez `--send` to dry run (bez sieci i bez tokenu: pokazuje tytuł, opis,
   tagi, prywatność, quotę i **kod akceptacji**); `--send --approve KOD` wysyła dokładnie to, co pokazał dry run (kod = skrót kanału, nazwy i rozmiaru
   pliku, metadanych, miniatury, playlisty). Ta sama akceptacja idzie raz (`~/.local/state/vp-youtube/sent.jsonl`, `--again` świadomie).
   `--publish-at` wymusza private (API przyjmuje `publishAt` tylko dla private), publiczność wymaga `--privacy public` wprost.
   Token musi należeć do kanału z profilu (handle, ew. id) — inaczej odmowa przed pierwszym bajtem. Rekord wysyłki powstaje zaraz po id filmu,
   więc padnięta miniatura/playlista nie powoduje drugiego uploadu (`finish` dokańcza).
4. Sekrety: `client_id` i `client_secret` klienta Desktop w Infisicalu (`YT_<KANAŁ>_CLIENT_ID/_SECRET`), wstrzykiwane mostem jako env — nigdy w repo ani w pliku.
   **Refresh token: plik `~/.config/vp-youtube/<kanał>.token.json` (tryb 600, odmowa odczytu przy luźniejszych uprawnieniach), poza repo;** zmienna
   `YT_<KANAŁ>_REFRESH_TOKEN` ma pierwszeństwo, więc token można później przenieść do vaultu bez zmiany kodu. Dlaczego plik, nie vault: token powstaje
   interaktywnie na laptopie po zgodzie w przeglądarce (agent nie czyta sekretów przez przeglądarkę, ADR vaultu), zapis do vaultu to osobny krok
   (`wl-paste | infisical_set.py`), a plik 600 poza repo to ten sam poziom ochrony co istniejące tokeny LinkedIn i YouTube.
5. Logowanie: PKCE + pętla zwrotna `127.0.0.1` (klient Desktop; dokumentacja Google wymaga PKCE), zakresy `youtube.upload` i `youtube.force-ssl`.
   `auth` weryfikuje kanał PRZED zapisem tokenu.

**Fakty z dokumentacji (czytane 2026-11-29):** `videos.insert` kosztuje 1 jednostkę w osobnym koszyku 100 uploadów dziennie; pozostałe metody mają
10 000 dziennie (reset o północy czasu pacyficznego); `thumbnails.set` 50, `playlistItems.insert` 50, `videos.list` 1, `channels.list` 1;
miniatura jpeg/png do 50 MB; tytuł 100 znaków, opis 5000 bajtów, tagi 500 znaków (przecinki się liczą); `publishAt` tylko dla private.
**Korekta założenia:** od 2026-11-02 filmy z niezweryfikowanych projektów API NIE są już wymuszane jako private (odwrócenie polityki z 2020-07-28;
developers.google.com/youtube/v3/revision_history). Domyślne private zostaje naszą decyzją bezpieczeństwa, nie wymogiem Google.

**Rozważone:** (a) `google-api-python-client` i `google-auth-oauthlib` jak w starych skryptach: odrzucone (zależności, trudniejsze mockowanie, ~30 MB wheel w CI). (b) Klucz API zamiast OAuth:
nie pozwala na upload. (c) Jedno konto Google dla obu kanałów: Arek musi autoryzować własny kanał własnym kontem, a profil to weryfikuje.
(d) Konto usługi: YouTube Data API nie obsługuje kont usługi dla uploadu.

**Ryzyka:**
- Ekran zgody w trybie „Testing” wystawia refresh token ważny **7 dni** (dokumentacja OAuth 2.0 Google, dla zakresów poza podstawowymi) — do produkcyjnej pracy ekran zgody
  musi mieć status „In production” (niezweryfikowana aplikacja pokazuje ostrzeżenie, token nie wygasa po 7 dniach); opisane w `docs/youtube-upload.md`.
- `youtube.upload`/`force-ssl` to zakresy wrażliwe: weryfikacja aplikacji jest wymagana dopiero przy użytkownikach spoza testowych; nie sprawdzone tu, jak Google traktuje aplikację
  w produkcji z jednym użytkownikiem (do potwierdzenia przy pierwszym logowaniu).
- Jeden kanał Arka może mieć inny handle niż `dylematy`: profil jest danymi, a `auth` odmówi i poda znaleziony handle.
- Quota: 100 uploadów dziennie i 10 000 jednostek; 18 shortów + long z miniaturami i playlistą = ok. 19 + 19*50 + 19*50 = 1 900 jednostek, pod limitem.

**Konsekwencje:** stare `youtube/yt_*.py` zostają (poza repo, tylko dla kanału Kamila), nowy kod ich nie importuje. Rollback = revert commita; usunięcie profilu = usunięcie obiektu z JSON.
