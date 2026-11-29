# ADR-0032 — Whisper na GPU (Vulkan), CPU jako zapas

Data: 2026-11-28 | Status: przyjęte (2026-11-29: cały film 938 s CPU -> 197 s GPU) | Drzwi: dwukierunkowe (`VP_WHISPER=cpu` wraca do starego) | Przegląd: po pierwszym pełnym renderze z GPU

**Kontekst:** Kamil 2026-11-28: „czemu renderowanie nie wykorzystuje GPU mocniej?”. Laptop: AMD Strix Halo, Radeon 8060S
(RADV), pamięć wspólna (GTT 96 GiB + 16 GiB VRAM). Bramki `words_check` (cut, sound) i `retake_check` puszczają
whisper.cpp large-v3 na CPU (24 wątki z `cpu_budget`): na filmie 31 min to ~15 + ~15-30 + ~30 min, przez cały ten czas
CPU jest zajęty i render na nie czeka. Kodowanie wideo i filtry ffmpeg zostały zmierzone osobno
(`docs/gpu-2026-11-28.md`).

**Pomiar (nie lektura):** whisper.cpp 231638a zbudowany z `-DGGML_VULKAN=ON` w osobnym katalogu, ten sam model, te same
flagi co w pipeline. Liczby i warunki: `docs/gpu-2026-11-28.md`. W skrócie: GPU 4,4x czasu rzeczywistego przy pół
rdzenia CPU; 0,44 % słów inaczej niż build CPU (3 z 688), czasy DTW mediana 0 ms.

**Decyzja:**
1. Jedno miejsce wybiera build: `whisper_bin.py` (`VP_WHISPER=auto|cpu|gpu`, domyślnie `auto` = build GPU w
   `whisper.cpp/build-vulkan`, gdy jest i jest `/dev/dri/renderD128`). Wołający (`chunked_whisper`, `words_check`,
   `retake_check`, `verify_cut`, `spot_check`, `run_whisper.sh`) nie znają już ścieżki do binarki.
2. Zapas: przebieg GPU zakończony błędem, timeoutem albo niemożliwy do uruchomienia idzie jeszcze raz na CPU; od tej
   chwili cały proces zostaje na CPU (log na stderr).
3. Jedno porównanie nigdy nie miesza buildów (różnią się o ~0,4 % słów, a `words_check sound` traktuje każde brakujące
   słowo jako problem): pamięć `<media>.heard.txt` ma build w kluczu, a gdy rough i film wyszły z różnych buildów, oba
   idą jeszcze raz na CPU.
4. Kodowanie finału: `video_enc.py`, domyślnie `VP_ENCODER=auto` = h264_vaapi CQP 16 (jedyny zmierzony wariant VAAPI
   z SSIM i XPSNR >= libx264 crf 18, plik 1,6x większy na longu, 2x na shorcie), gdy węzeł GPU jest dostępny, inaczej libx264 z powodem na
   stderr; `VP_ENCODER=x264` = jak przed 2026-11-29. Zapas: błąd enkodera albo zła liczba klatek w oknach = cały obraz
   jeszcze raz na libx264. Log mówi, co naprawdę liczyło (`assemble: video encoder ...`). Powód zmiany (2026-11-29,
   Kamil: cały sprzęt; `docs/gpu-2026-11-28.md` sekcja 7): sam jeden render jest równie szybki na obu, przy 3 shortach
   naraz VAAPI 51,6 s wobec 58,0 s na short, a jakość wyższa.
5. Build GPU jest opcjonalny (`install/build_whisper_gpu.sh`, `install/check.sh` pokazuje go jako opcję): na maszynie bez
   Vulkana wszystko działa jak przed tą zmianą.
6. (2026-11-29, „wykorzystaj cały sprzęt”) Okna etapu 2 po 2 naraz (`VP_WINDOW_JOBS`, `chunks.DEFAULT_JOBS = 2`, górna
   granica 4): jedno okno zajmuje ~13 z 32 rdzeni, dwa dają +31 % fps na 900 klatkach i −10 % czasu etapu 2 na całym
   longu (24,9 wobec 27,6 min), na 2 min filmu 72 wobec 87-109 s, przy ~20 GB RAM (~10 GB na okno); obraz klatka w klatkę ten sam.
   Pierwsze nieudane okno przerywa render (okna jeszcze nie zaczęte są odwoływane). Odrzucone: 3-4 okna domyślnie
   (+36 %, ale 32-52 GB przy limicie heavy.slice 64G), dekodowanie `-hwaccel vaapi` (0 %), tmpfs (zapis 3,5 MB/s),
   Cofnięcie: `VP_WINDOW_JOBS=1`, `VP_ENCODER=x264`.

**Odrzucone:** ROCm/HIP (na systemie jest tylko `libamdhip64` bez SDK; gfx1151 = nowy cel, Vulkan na RADV działa od razu
z repo Ubuntu, bez sterownika spoza systemu); faster-whisper (`transcribe.py`) na GPU nie mierzony: to zapasowa ścieżka, nie bramki.

**Koszt cykliczny:** jeden build więcej do przebudowania przy zmianie wersji whisper.cpp (`install/build_whisper_gpu.sh`,
~3,5 min na 6 rdzeniach); nic w chmurze, 0 zł.

**Ryzyka:** inne słowa niż na CPU w pojedynczych miejscach (bramka cut ma już tolerancję na pomyłki whispera); sterownik
Mesa po aktualizacji może przestać działać -> zapas CPU, w logu `whisper_bin: the GPU build failed`.
