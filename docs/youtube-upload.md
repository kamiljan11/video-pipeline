# Wysyłka filmu na YouTube przez API

Dla Kamila i Arkadiusza. Kod: `yt_publish.py`, profile kanałów: `style/youtube_channels.json`, decyzja: ADR-0035.
**Nic się nie wysyła samo:** każdy upload to osobna komenda z kodem akceptacji, a domyślnie film trafia jako prywatny.

## Część A — jednorazowo, robi właściciel kanału (Arek dla Dylematów, Kamil dla swojego)

Tego kodu nie da się zrobić za Was: wymaga zalogowania do Google właściwym kontem.

1. **Projekt Google Cloud.** Wejdź na console.cloud.google.com zalogowany kontem, które jest właścicielem kanału (albo kontem Kamila,
   jeśli jeden projekt ma obsługiwać oba kanały; wtedy klient jest jeden, a sekrety dublujecie pod obiema nazwami). Utwórz projekt (np. `video-pipeline-yt`)
   albo wybierz istniejący.
2. **Włącz API:** „APIs & Services” → „Library” → „YouTube Data API v3” → Enable.
3. **Ekran zgody (OAuth consent screen):** typ „External”, nazwa aplikacji, e-mail wsparcia. Zakresy możesz zostawić puste (aplikacja poprosi o nie sama).
   Status publikacji:
   - **„Testing” + dodany test user (konto właściciela kanału):** działa od razu, ale **refresh token wygasa po 7 dniach** i trzeba powtarzać `auth`.
   - **„In production” (przycisk „Publish app”):** token nie wygasa po 7 dniach; Google pokaże ostrzeżenie „niezweryfikowana aplikacja” przy logowaniu
     (to Twoja własna aplikacja: „Advanced” → przejdź dalej). Pełna weryfikacja aplikacji jest dla użytkowników spoza Waszego grona i nie jest tu potrzebna.
     **Zalecane dla stałej pracy.**
4. **Klient OAuth:** „Credentials” → „Create credentials” → „OAuth client ID” → typ **Desktop app** → pobierz JSON (`client_id`, `client_secret`).
5. **Sekrety do vaultu (nigdy do repo, nigdy na czat).** Na laptopie Kamila, wartość ze schowka/stdin:
   ```bash
   wl-paste -n | python3 ~/infisical/infisical_set.py YT_DYLEMATY_CLIENT_ID
   wl-paste -n | python3 ~/infisical/infisical_set.py YT_DYLEMATY_CLIENT_SECRET
   ```
   (dla kanału Kamila: `YT_KAMILJAN_CLIENT_ID/_SECRET`). Zweryfikuj: `python3 ~/infisical/infisical_bridge.py check` pokazuje nazwy.
6. **Logowanie kanału** (po stronie właściciela kanału, w jego przeglądarce):
   ```bash
   cd ~/Dane/video-pipeline
   python3 ~/infisical/infisical_bridge.py run --secrets YT_DYLEMATY_CLIENT_ID,YT_DYLEMATY_CLIENT_SECRET -- python3 yt_publish.py auth dylematy
   ```
   Skrypt wypisze adres: otwórz go, wybierz konto, które jest **właścicielem kanału Dylematy** (przy koncie z wieloma kanałami wybierz właściwy kanał marki), kliknij „Allow”.
   Program sprawdzi kanał: jeśli token należy do innego kanału niż `expected_handle` w profilu, **odmówi i nic nie zapisze**.
   Po sukcesie wypisze `id` kanału: wpisz je do `expected_channel_id` w `style/youtube_channels.json` (twardsze zabezpieczenie niż sam handle).
   Token ląduje w `~/.config/vp-youtube/dylematy.token.json` (tryb 600, poza repo).
7. Jeśli handle kanału Arka jest inny niż `dylematy`, popraw `expected_handle` w profilu (to dane, nie kod).

## Część B — wysyłka filmu

Pliki z `out/youtube/long.md` (tytuły A/B/C, opis, tagi) i miniatura z `out/thumbnails/`. Komendy przez most (env z sekretami):

```bash
S="python3 ~/infisical/infisical_bridge.py run --secrets YT_DYLEMATY_CLIENT_ID,YT_DYLEMATY_CLIENT_SECRET -- python3 yt_publish.py"
# 1) próba: nic nie wysyła, pokazuje co poszłoby, koszt quoty i kod akceptacji
python3 yt_publish.py upload dylematy out/long.mp4 --md out/youtube/long.md --variant A --thumb out/thumbnails/long_A.jpg --publish-at 2026-12-03T17:00:00Z
# 2) wysyłka dokładnie tego, co pokazała próba (kod z kroku 1)
$S upload dylematy out/long.mp4 --md out/youtube/long.md --variant A --thumb out/thumbnails/long_A.jpg --publish-at 2026-12-03T17:00:00Z --send --approve KOD
```

- Domyślnie **prywatny**; `--publish-at` (czas z zoną, np. `...Z`, minimum 5 minut w przód) ustawia planowaną publikację (film zostaje prywatny do tej chwili);
  `--privacy unlisted|public` tylko świadomie.
- Short: dodaj `--short` (miniatura po zakończeniu obróbki, jak każe dokumentacja), plik `out/youtube/shorts/<id>.md`, `--playlist nazwa-lub-id`.
- `--synthetic` zaznacza „zawiera zmienione/syntetyczne treści” (np. głos lub obraz generowany), `--made-for-kids` kierowanie do dzieci; domyślne z profilu.
- Padła miniatura/playlista po uploadzie: film już jest na kanale, program mówi który; dokończ `yt_publish.py finish dylematy ID_FILMU --thumb ... --playlist ...`.
- Ta sama akceptacja idzie raz; błąd 5xx jest ponawiany z odstępem 2/4/8 s; błędy mają w treści film, kanał i wywołanie.
- Dzienny limit: 100 uploadów i 10 000 jednostek (miniatura 50, playlista 50); long + 18 shortów to ok. 1 900.

## Co sprawdzono, a co nie

Sprawdzone: testy na mockach (bez sieci). **Nie sprawdzone:** żaden prawdziwy upload, logowanie ani wywołanie Google — to wymaga Waszych kont. Pierwszą wysyłkę zrób
na krótkim filmie jako prywatnym i obejrzyj go w YouTube Studio.
