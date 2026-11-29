# RUNBOOK

## LinkedIn: kolejka i timer (`linkedin.py`, ADR-0009, ADR-0027)

Wszystko na laptopie (`kamil-jan`); token `~/.config/linkedin/token.json`, stan `~/.local/state/vp-linkedin/`.

| sytuacja | co zrobić |
|---|---|
| Włączyć timer (decyzja Kamila) | `systemctl --user link ~/Dane/video-pipeline/deploy/vp-linkedin-run-due.service ~/Dane/video-pipeline/deploy/vp-linkedin-run-due.timer ~/Dane/video-pipeline/deploy/vp-linkedin-failed.service` potem `systemctl --user enable --now vp-linkedin-run-due.timer` |
| Wyłączyć | `systemctl --user disable --now vp-linkedin-run-due.timer` |
| Czy timer chodzi | `systemctl --user list-timers vp-linkedin-run-due.timer`; bez sesji tylko z lingering (`loginctl show-user $USER -p Linger`) |
| Powiadomienie „LinkedIn: post nie wyszedł” | `OnFailure=` przebiegu z exit 1; przyczyna w logach, dalej wiersze niżej |
| Logi | `journalctl --user -u vp-linkedin-run-due.service -n 100`; nieudane przebiegi: `systemctl --user --failed` |
| Co jest w kolejce | `python3 linkedin.py queue list` (stan: `waiting`, `due`, `done`, `late`, `stuck <stan>`) |
| `late` (laptop był wyłączony > 3 h) | post nie wyszedł; `queue remove <spec>`, potem `queue add <spec> --at "<nowy czas>" --approve <ten sam kod>` |
| `stuck unknown`/`stuck pending` | post mógł wyjść: sprawdź profil (Aktywność > Posty). Jest: wpisz `"state": "published"` i URL do `<dir>/linkedin.published.json`. Nie ma: skasuj ten plik; następny tik opublikuje |
| `N failed publish attempts` | przyczyna w journalu (`FAILED ...`); napraw (token, plik, treść), potem `queue remove` + `queue add` (zeruje licznik prób) |
| `approval code is X now, Y when queued` | plik zmienił się po akceptacji (np. ponowny render shorta): nowy dry run, nowe OK Kamila, `queue remove` + `queue add` z nowym kodem |
| Token wygasa (stop 3 dni przed) | `python3 ~/infisical/infisical_bridge.py run --secrets LINKEDIN_CLIENT_ID,LINKEDIN_CLIENT_SECRET -- python3 linkedin_auth.py` (Kamil klika „Zezwól”) |
| Pierwszy komentarz nie wyszedł (exit 1, `FAILED`/`UNKNOWN`) | `python3 linkedin.py comment <spec>` (przy `UNKNOWN` najpierw sprawdź pod postem, potem `--checked`) |
| Repo przeniesione / po merge | popraw ścieżkę w `deploy/vp-linkedin-run-due.service` (`WorkingDirectory`, `ExecStart`), `systemctl --user daemon-reload` |

## GPU: whisper (Vulkan) i enkoder VAAPI (ADR-0032, `docs/gpu-2026-11-28.md`)

| objaw / potrzeba | co zrobić |
|---|---|
| bramki whispera wolne, w logu brak `whisper_bin: gpu` | `bash install/build_whisper_gpu.sh` (build w `whisper.cpp/build-vulkan`); test 2 s ciszy musi pokazać `using Vulkan0 backend` |
| w logu `whisper_bin: the GPU build failed (...)` | GPU padło, przebieg poszedł na CPU (wynik poprawny, wolniej); do końca procesu zostaje CPU. Na stałe: `VP_WHISPER=cpu` |
| `words_check: ... both again on the CPU` | jedna strona porównania wpadła na CPU: obie liczone ponownie na CPU, nic nie trzeba robić |
| `run_whisper.sh` kończy `FAILED_FILES ...` i exit 1 | wymienione wavy nie mają `.words.json`; log w `<wav>.whisper.log`; ponowne uruchomienie liczy tylko brakujące |
| enkoder obrazu | domyślnie `VP_ENCODER=auto`: h264_vaapi CQP 16 na GPU, gdy `/dev/dri/renderD128` jest dostępny (plik 1,6-2x większy: 1,6x long, 2x short), inaczej libx264 z powodem na stderr; `VP_ENCODER=x264` = sam CPU. Co liczyło: linia `assemble: video encoder ...` w logu; błąd VAAPI = `assemble: the VAAPI encode failed ...` i cały obraz jeszcze raz na libx264 (`... (fallback)`). Skrypty spoza Pythona: `python3 video_enc.py` = wybór jako JSON |
| render szybciej / mniej RAM | `VP_WINDOW_JOBS=N` okien etapu 2 naraz (domyślnie 2 = ~20 GB, ~10 GB na okno; 1 = po kolei, ~9-10 GB, jedyny wariant pod `MemoryMax=16G`; 4 = ~50 GB; limit pamięci daje tylko unit systemd `vp-*` w heavy.slice, `run_v4.sh` wprost nie ma limitu). Szybciej: `powerprofilesctl launch -p performance -r render -- bash run_v4.sh ...` (+15-72 %, profil wraca sam) |
| inny węzeł GPU | `VP_VAAPI_DEVICE=/dev/dri/renderD129` (enkoder); whisper używa urządzenia Vulkan 0 |
