# ADR-0035 — Wysyłka na YouTube przez API, jeden profil na kanał

Data: 2026-11-29 | Status: proponowane (kod gotowy i przetestowany na mockach; konta, zgody i pierwszy żywy upload czekają na Kamila/Arka) | Drzwi: dwukierunkowe | Przegląd: 2027-02-28

**Kontekst:** Kamil (2026-11-29): „ogarnąć API YouTube dla Arkadiusza, żeby to, co robimy, można było puszczać przez API”.
Dotychczas wysyłkę robiły trzy skrypty poza repo (`youtube/yt_*.py`, katalog w `.git/info/exclude`) na sztywno pod kanał Kamila:
handle, katalog tokenu i numer projektu GCP w kodzie. Nie dało się ich opublikować (repo jest publiczne) ani skierować na kanał Arka (Dylematy).

**Cel / non-goals:** cel = każdy film z pipeline'u można wysłać na wskazany kanał jednym, sprawdzonym poleceniem, bez przepisywania metadanych.
Poza zakresem: przypinanie komentarza (API tego nie umie), weryfikacja aplikacji przez Google, wysyłka na TikTok/Instagram, harmonogram publikacji poza `publishAt`.

**Decyzja:**
1. Kanał = profil z danymi w `style/youtube_channels.json`: oczekiwany handle (po pierwszym logowaniu też `expected_channel_id`), NAZWY sekretów
   (`client_secret_json_env`, `refresh_token_env`), język, kategoria, domyślne `selfDeclaredMadeForKids` i `containsSyntheticMedia`, nazwane playlisty.
   Nowy kanał = nowy obiekt w JSON, bez zmian w kodzie (Parnas: to, co się zmienia najczęściej, siedzi w danych). Profil nie zawiera żadnego sekretu.
2. `yt_publish.py`: jeden moduł, tylko biblioteka standardowa (`urllib`), bez `google-api-python-client`. Powód: CI instaluje wyłącznie
   `requirements.txt`; nowa zależność = wpis w manifeście i nowa powierzchnia ataku, a używamy kilku wywołań REST (resumable upload, channels.list,
   thumbnails.set, playlistItems.insert, videos.list). HTTP i vault są wstrzykiwane, więc testy działają bez sieci i bez vaultu.
3. Metadane z istniejących plików `out/youtube/*.md` (te same sekcje, które czytają `title_check` i `desc_check`): zero drugiego źródła prawdy. Próba
   sprawdza limity zasobu `videos` i odmawia przy nieuzupełnionym `{{LONG_URL}}` / `[LINK: ...]`.
4. Bezpieczeństwo wysyłki: domyślnie `privacyStatus=private`; `upload` bez `--send` = próba bez sieci, sekretów i vaultu; `--send --approve KOD`
   wysyła dokładnie to, co pokazała próba. **Kod to potwierdzenie treści polecenia (skrót kanału, zawartości pliku próbkowanej z głowy i ogona, ciała
   zapytania, treści miniatury, playlisty), nie zgoda człowieka**; zgodę na konkretny film daje Kamil lub Arek na czacie, przed `--send`.
   Kod jest zajmowany w rejestrze `sent.jsonl` pod `flock` PRZED pierwszym bajtem (dwa równoległe uruchomienia nie przejdą oba); po awarii zostaje wpis
   „started”, a kolejna próba wymaga `--again`. `--publish-at` wymusza private. Token musi należeć do kanału z profilu, sprawdzane przed uploadem.
5. Sekrety wyłącznie w Infisicalu (projekt MAS Group, env dev), wstrzykiwane przez most: `YT_<KANAŁ>_CLIENT_SECRET_JSON` (cały plik klienta Desktop) i
   `YT_<KANAŁ>_REFRESH_TOKEN`. **Refresh token powstaje w `auth` i jest zapisywany prosto do vaultu (POST, a przy istniejącym PATCH), potem czytany z powrotem
   i porównywany; nie trafia na dysk, do repo, na ekran ani do logu.** Wcześniejsza wersja zapisywała go w pliku 600 poza repo; zmienione na wymaganie
   „sekrety tylko przez most”, co usuwa też problem trwałości i atomowości pliku.
6. Logowanie: klient Desktop, PKCE, pętla zwrotna `127.0.0.1`; zakresy `youtube.upload` i `youtube.force-ssl`. Zdalnie (właściciel kanału nie siedzi przy laptopie)
   `auth --remote`: program wypisuje link ze stałym portem przekierowania, właściciel zatwierdza i odsyła **adres, na którym zakończyła się przeglądarka** (błąd strony
   jest oczekiwany); weryfikator PKCE i `state` zostają w procesie, `state` jest sprawdzany. Device flow odpada: dla YouTube dopuszcza tylko zakresy `youtube` i
   `youtube.readonly`; OOB (kopiuj kod) Google wyłączył. `auth` sprawdza kanał PRZED zapisem tokenu.
7. Upload: wznawialny (resumable), fragmenty 8 MiB; po każdym fragmencie i po każdej awarii program pyta serwer o faktyczny offset (puste PUT `bytes */rozmiar`),
   a nie zakłada, że wysłane = zapisane; serwer, który nie postępuje przez 5 rund, zatrzymuje upload. 5xx, 429 i brak odpowiedzi: ponowienia 2/4/8 s; 401: jedno
   odświeżenie tokenu. Błędy niosą film, kanał i wywołanie. Padnięta miniatura/playlista nie powoduje drugiego uploadu (`finish` dokańcza).

**Fakty z dokumentacji (czytane 2026-11-29, developers.google.com/youtube/v3):** `videos.insert` kosztuje 1 jednostkę w osobnym koszyku 100 uploadów dziennie;
pozostałe metody mają 10 000 dziennie; `thumbnails.set` 50, `playlistItems.insert` 50, `videos.list` 1, `channels.list` 1; miniatura jpeg/png do 50 MB; tytuł 100 znaków,
opis 5000 bajtów, tagi 500 znaków (przecinki się liczą); `publishAt` tylko dla private; API nie ma metody przypinania komentarza.
**Korekta założenia z zadania:** od 2026-11-02 filmy z niezweryfikowanych projektów API NIE są wymuszane jako private (odwrócenie polityki z 2020-07-28; revision_history).
Domyślne private zostaje naszą decyzją, a po uploadzie program ostrzega, gdy YouTube ustawił inną prywatność niż zamówiona. Oba przypadki opisane w `docs/youtube-upload.md`.

**Rozważone:** (a) `google-api-python-client` i `google-auth-oauthlib` jak w starych skryptach: odrzucone (zależności, trudniejsze mockowanie). (b) Klucz API zamiast OAuth:
nie pozwala na upload. (c) Jedno konto Google dla obu kanałów: Arek autoryzuje własny kanał własnym kontem, a profil to weryfikuje. (d) Konto usługi: YouTube Data API
nie obsługuje go dla uploadu. (e) Refresh token w pliku 600: odrzucone na rzecz vaultu (punkt 5).

**Koszt cykliczny:** 0 zł (YouTube Data API ma darmową quotę; Google Cloud nie wymaga karty do tego zadania). Pracą jest: odnowienie zgody, gdyby ekran zgody wrócił do „Testing”
(token 7 dni), oraz przegląd tej decyzji co kwartał (polityka Google już raz się odwróciła).

**Ryzyka:**
- Ekran zgody w trybie „Testing” daje refresh token ważny 7 dni; do pracy stałej musi być „In production” (ostrzeżenie o niezweryfikowanej aplikacji jest oczekiwane).
  Nie sprawdzone żywo, jak Google traktuje aplikację w produkcji bez weryfikacji dla jednego użytkownika.
- Handle `dylematy` w profilu Arka jest przypuszczeniem; `auth` odmówi i poda znaleziony handle. Imię Arka i nazwa kanału są w publicznym repo w profilu (nazwa kanału jest publiczna).
- Skrót pliku w kodzie to głowa + ogon + rozmiar (pliki mają kilka GB): zmiana tylko w środku pliku nie zmieni kodu. Zgoda człowieka jest i tak osobnym krokiem.
- Quota: 100 uploadów i 10 000 jednostek dziennie; long + 18 shortów ≈ 1 900 jednostek.

**Konsekwencje:** stare `youtube/yt_*.py` zostają (poza repo, tylko dla kanału Kamila), nowy kod ich nie importuje. Rollback = revert commita; usunięcie kanału = usunięcie obiektu z JSON
i sekretów z vaultu.
