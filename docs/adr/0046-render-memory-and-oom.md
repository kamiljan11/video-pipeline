# ADR-0046 — A render that runs out of memory loses, not the desktop or the Claude app

Data: 2026-12-09 | Status: przyjete (agent, zadanie A-H z 2026-12-08) | Drzwi: dwukierunkowe | Przeglad: 2027-01-09

> Numery 0042-0045 zajmują niezmergowane gałęzie (blog, posty: `docs/adr/0042-carousel-ref-gate.md`, `0043-*`, `0044-*`); ta gałąź zaczyna od 0046, żeby się nie zderzyć.

**Kontekst:** 2026-12-08 15:08 UTC systemd-oomd (user@1000.service: `ManagedOOMMemoryPressure=kill`, 50 %) killed the
Claude desktop app scope (49.7 GB peak after 3d 21h) while the long's 2K render sat in a vp-* unit at `MemoryMax=28G` with
13695 tasks in assemble (2 stage-2 windows of 8-14 GB each). The render was not chosen: oomd ranks candidates by pressure
and usage, and the app scope was the biggest. Every session of that day died with it.

**Kryteria:** (1) the render never pushes its unit to the cap by design; (2) when memory runs out anyway, the render's unit
goes first; (3) the same picture whatever the parallelism (a film is re-made from cache); (4) no change in `~/.claude`.

| Kryterium (waga %) | A: only lower `VP_WINDOW_JOBS` by hand | B: fit windows to the unit's MemoryMax + cap window threads + oomd/OOM preferences shipped in `deploy/` | C: one window always |
|---|---|---|---|
| Not at the cap (35 %) | 2: depends on remembering | 5: `chunks.fit_memory` reads the unit's `memory.max` | 5 |
| Render goes first (30 %) | 1 | 5: Claude scope `ManagedOOMPreference=avoid`, vp-* `OOMScoreAdjust=800` | 1 |
| Same picture (20 %) | 5 | 5: window threads fixed per machine, not per job count | 5 |
| Speed (15 %) | 4 | 4: 2 windows when the unit has room (>= 32 GB) | 2: ~2x slower stage 2 |
| **Suma wazona** | 2.60 | 4.85 | 3.35 |

**Decyzja:** B.
- `chunks.fit_memory`: a unit capped at >= 16 GB (a long's render) runs `(MemoryMax - 4 GB) // 14 GB` windows at once, at
  least 1 (28G -> 1, 40G -> 2). Short scopes (run_short.sh `asm` 8G) keep their number: their windows are small.
- `-filter_complex_threads` and the encoder's `-threads` per window = `cpu_budget.per_job(chunks.DEFAULT_JOBS)` (12 on 32
  cores). Measured on a 20-card window: peak threads 443 -> 348, same time (3.55 -> 3.33 s). Threads mostly come from the
  inputs (ffmpeg 8: demux + decoder threads per card), so the memory fit, not the thread cap, is what keeps the unit off the cap.
- Not capped: the libx264 of stage-1 piece cuts. A fixed `-threads` there made the film differ from run to run
  (tests/test_window_jobs.py: 3 pictures in 5 runs); the 13695 tasks were the windows.
- `deploy/vp-.service.d/20-oom-victim.conf` (`OOMScoreAdjust=800`) and
  `deploy/app-com.anthropic.Claude-.scope.d/95-oom-avoid.conf` (`ManagedOOMPreference=avoid`; respected because the scope
  and the monitored user@1000.service have the same owner, systemd.resource-control(5)). Installed as copies by
  `deploy/install-units.sh` (installed on the laptop 2026-12-09 19:39 UTC: both Claude scopes show `avoid`).
- Still Kamil's habit, not code: restart the Claude app before a long render (49.7 GB after 4 days).

**Koszt cykliczny:** after a change in `deploy/`: `bash deploy/install-units.sh`. If a long window ever needs more than
14 GB, raise `chunks.WINDOW_GB` from a measured peak (`systemctl --user show <unit> -p MemoryPeak`).
