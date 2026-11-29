# Wysyłka filmu na YouTube przez API

Dla Kamila i Arkadiusza. Kod: `yt_publish.py`, profile kanałów: `style/youtube_channels.json`, decyzja: ADR-0035.
Instrukcja dla Arka do założenia projektu w Google Cloud jest osobnym plikiem (Arek-YouTube-API-instrukcja); ten dokument zaczyna się tam, gdzie ona się kończy.

**Zasady, które program egzekwuje:**
- `upload` bez `--send` to **próba** (dry run): nic nie wysyła, nie czyta sekretów, nie łączy się z siecią. Pokazuje, co by poszło, każdy przekroczony limit, koszt w quocie i **kod potwierdzenia**.
- `--send --approve KOD` wysyła dokładnie to, co pokazała próba, jeden raz. Kod to skrót wszystkiego, co wychodzi (kanał, plik, tytuł, opis, tagi, prywatność, czas, miniatura, playlista). Zmiana czegokolwiek zmienia kod.
- **Kod nie jest zgodą człowieka**, tylko potwierdzeniem, że komenda jest tą, którą widziano. Zgodę na konkretny film daje Kamil (kanał Kamila) albo Arek (Dylematy) wcześniej, na czacie. Bez niej nikt nie uruchamia `--send`.
- Domyślnie film jest **prywatny**. Publiczny tylko z `--privacy public` wprost.
- Token musi należeć do kanału z profilu (handle, a po pierwszym logowaniu id). Inny kanał = odmowa przed pierwszym bajtem.
- Sekrety: tylko z Infisicala przez most; refresh token też leży w vaultcie (nie na dysku, nie w repo).

## Kto co robi

| Krok | Kto | Gdzie |
|---|---|---|
| Projekt Google Cloud, API, ekran zgody „In production”, klient Desktop, plik JSON | Arek | jego konto, według instrukcji |
| Wysłanie pliku JSON | Arek | Signal / WhatsApp do Kamila, potem usuwa wiadomość |
| JSON do vaultu jako `YT_AREK_CLIENT_SECRET_JSON` | Kamil | laptop |
| Zgoda na kanale (`auth --remote`) | Arek klika link, Kamil wkleja adres | laptop Kamila |
| `expected_channel_id` w profilu | Kamil | `style/youtube_channels.json` |
| Zgoda na konkretny film, potem `upload` | Arek / Kamil | laptop Kamila |

## A. Jednorazowo

### A1. Projekt i klient (Arek, 15–20 min)
Dokładnie jak w instrukcji dla Arka: projekt, YouTube Data API v3, ekran zgody *External* z Arkiem jako użytkownikiem testowym, **„Opublikuj aplikację” (In production)**, klient **Desktop app**, pobranie JSON. Bez „In production” refresh token wygasa po 7 dniach i program przestaje działać (objaw: `invalid_grant`, komunikat każe uruchomić `auth` ponownie).

### A2. JSON do vaultu (Kamil)
Plik z Signala zapisz poza repo, wciśnij do vaultu jedną linią (wartość nie trafia na ekran ani do historii) i usuń plik:
```bash
python3 -c "import json,sys;print(json.dumps(json.load(open(sys.argv[1]))))" ~/Downloads/client_secret_XXXX.json | python3 ~/infisical/infisical_set.py YT_AREK_CLIENT_SECRET_JSON
python3 ~/infisical/infisical_bridge.py check   # ma pokazać nazwę YT_AREK_CLIENT_SECRET_JSON
shred -u ~/Downloads/client_secret_XXXX.json
```
Dla kanału Kamila ten sam krok z `YT_KAMILJAN_CLIENT_SECRET_JSON` (jeden projekt może obsługiwać oba kanały: wtedy wartość jest ta sama pod dwiema nazwami).

### A3. Zgoda na kanale — Arek nie siedzi przy laptopie Kamila (`--remote`)
Stary tryb „wklej kod” (OOB) Google wyłączył, a lokalny odbiornik wymaga przeglądarki na tym samym komputerze, więc zdalnie działa tak:
```bash
cd ~/Dane/video-pipeline
python3 ~/infisical/infisical_bridge.py run --secrets YT_AREK_CLIENT_SECRET_JSON -- python3 yt_publish.py auth --channel arek --remote
```
1. Program wypisuje **link**. Zostaw ten terminal otwarty (klucz PKCE jest w jego pamięci; po zamknięciu link przestaje działać).
2. Wyślij link Arkowi (Signal). Arek otwiera go zalogowany kontem, które jest **właścicielem kanału Dylematy**, wybiera właściwy kanał i klika „Allow” (ostrzeżenie „Google nie zweryfikował tej aplikacji”: „Zaawansowane” → przejdź dalej; to jego własna aplikacja).
3. Przeglądarka Arka pokaże błąd strony `127.0.0.1:8771`. **To normalne.** Arek kopiuje cały adres z paska (zaczyna się od `http://127.0.0.1:8771/?state=`) i odsyła Kamilowi.
4. Kamil wkleja adres do terminala i Enter. Program sprawdza `state`, wymienia kod na token, **sprawdza do jakiego kanału należy token** (zły kanał = odmowa i nic nie zapisuje), zapisuje refresh token do vaultu jako `YT_AREK_REFRESH_TOKEN`, czyta go z powrotem i porównuje. Token nie pojawia się na ekranie ani w logu.
5. Na końcu program wypisuje `id` kanału: wpisz je w `style/youtube_channels.json` jako `expected_channel_id` (twardsze niż sam handle).

Gdy właściciel siedzi przy laptopie: `auth --channel kamiljan` bez `--remote` (odbiornik na pętli zwrotnej, wszystko w jednym kroku). Handle `dylematy` w profilu Arka jest **domyślnym przypuszczeniem**; jeśli kanał ma inny, `auth` odmówi i poda znaleziony handle. Popraw wtedy `expected_handle` (to dane, nie kod).

## B. Wysyłka filmu

Wejście: plik `out/youtube/long.md` albo `out/youtube/shorts/<id>.md` (sekcje `## Tytuły`, `## Opis`, `## Tagi`, opcjonalnie `## Kategoria`, `## Język`, `## Przypięty komentarz`), te same, które czytają `title_check` i `desc_check`; nic się nie przepisuje ręcznie. Miniatura z `out/thumbnails/`.

```bash
cd ~/Dane/video-pipeline
# 1) próba, bez sieci i bez sekretów
python3 yt_publish.py upload --channel arek out/long.mp4 --md out/youtube/long.md --variant A --thumb out/thumbnails/long_A.jpg --publish-at 2026-12-03T17:00:00Z
# 2) po zgodzie na ten film: wysyłka dokładnie tego, z kodem z kroku 1
python3 ~/infisical/infisical_bridge.py run --secrets YT_AREK_CLIENT_SECRET_JSON,YT_AREK_REFRESH_TOKEN -- \
  python3 yt_publish.py upload --channel arek out/long.mp4 --md out/youtube/long.md --variant A --thumb out/thumbnails/long_A.jpg --publish-at 2026-12-03T17:00:00Z --send --approve KOD
```

Próba kończy się kodem 1 i listą wszystkich problemów, gdy cokolwiek łamie limity: tytuł > 100 znaków, opis > 5000 bajtów, tagi > 500 znaków (przecinki się liczą), `<` lub `>` w tytule/opisie, **nieuzupełniony `{{LONG_URL}}` albo `[LINK: ...]`**, zły wariant tytułu, miniatura nie-jpeg/png lub > 50 MB, literówka w nazwie playlisty, `publishAt` w przeszłości.

- `--publish-at` (RFC 3339 ze strefą, najmniej 5 minut w przód) wymusza prywatny do tej chwili; API przyjmuje `publishAt` tylko dla prywatnych.
- Short: `--short` (miniatura po zakończeniu obróbki), `--playlist nazwa-lub-id`. Nazwy playlist są w profilu (`playlists`), id musi być prawdziwe.
- `--synthetic` i `--made-for-kids` ustawiają deklaracje; domyślne z profilu (`containsSyntheticMedia` false, dla dzieci false). **Deklarację syntetycznych treści (głos/obraz generowany) ocenia człowiek, nie program.**
- **Przypięty komentarz:** API YouTube nie ma metody przypinania (sprawdzone w dokumentacji: `comments` i `commentThreads` nie mają takiej operacji). Program po uploadzie **drukuje tekst z `## Przypięty komentarz`**; wklej go ręcznie w YouTube Studio i przypnij.
- Padła miniatura lub playlista po uploadzie: film jest już na kanale, program podaje jego id i komendę; dokończ `yt_publish.py finish --channel arek ID_FILMU --thumb ... --playlist ... --send` (bez `--send` to próba).
- Ten sam kod idzie raz (rejestr `~/.local/state/vp-youtube/sent.jsonl`, zajmowany pod blokadą **przed** pierwszym bajtem). Po przerwaniu w środku zostaje wpis „started”; kolejna wysyłka wymaga `--again` i to decyzja właściciela po sprawdzeniu w Studio, czy film nie istnieje. Nie ma wznowienia między uruchomieniami: przerwany upload zaczyna się od początku.
- Błędy 5xx, 429 i brak odpowiedzi są ponawiane (2, 4, 8 s); 401 w środku długiego uploadu odświeża token raz; wznowienie fragmentu idzie według offsetu zgłoszonego przez serwer. Każdy błąd w logu ma film, kanał i wywołanie.

## Prywatność: dwa przypadki (stan na 2026-11-29)

Do 2026-11-02 filmy wysyłane przez niezweryfikowany projekt API były **wymuszane jako prywatne** (polityka od 2020-07-28). Według historii zmian API (developers.google.com/youtube/v3/revision_history, czytane 2026-11-29) od 2026-11-02 to ograniczenie zniesiono. Skutki:
- Nasze domyślne `private` zostaje **decyzją bezpieczeństwa**, nie wymogiem Google. Zakładamy, że prywatność działa, ale po każdym uploadzie program porównuje to, co YouTube zwrócił, z tym, co zamówiono, i przy rozbieżności pisze `WARN`.
- Gdyby mimo to film wylądował jako prywatny wbrew prośbie o publiczny (stary reżim, inna konfiguracja projektu), zmień to w Studio; komunikat `WARN` o tym mówi.
- Nie sprawdzono tego żywo: żaden prawdziwy upload nie został wykonany.

## Limity (docs Google, czytane 2026-11-29)

- `videos.insert`: 1 jednostka, osobny koszyk **100 uploadów dziennie**; reszta metod: **10 000 jednostek dziennie** (reset o północy czasu pacyficznego). `thumbnails.set` 50, `playlistItems.insert` 50, `videos.list` 1, `channels.list` 1.
- Long + 18 shortów z miniaturami i playlistą: około 1 900 jednostek, pod limitem.
- Miniatura: jpeg lub png, do 50 MB.

## Co sprawdzono, a co nie

Sprawdzone: testy na mockach (bez sieci i bez vaultu): próba, kod, limity, `publishAt`, zły kanał, wznowienie fragmentów, ponowienia, rejestr, link zgody, zapis tokenu do vaultu (atrapa). **Nie sprawdzone:** żaden prawdziwy upload, żadne logowanie ani wywołanie Google, żaden zapis do prawdziwego vaultu, zachowanie projektu „In production” bez weryfikacji. Pierwsza wysyłka: krótki film, prywatny, obejrzany w YouTube Studio, po zgodzie właściciela.
