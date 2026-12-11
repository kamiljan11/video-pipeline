# video-pipeline: instructions for agents

1. Before working on a film, read [docs/PATHS.md](docs/PATHS.md): find the film's path (1 podcast, 2 Kamil's shorts,
   3 Kamil's longs, 4 monthly AI news, 5 style clone, 6 AI-clone shorts) and use only that path's rules, theme and entry.
   Not sure which path = ask, never mix.
2. The monthly AI news path lives only in `news/` (ADR-0050): nothing outside `news/` imports it, and it imports nothing
   from the root (`news/tests/test_isolation.py` fails otherwise). Its data is in `~/Dane/nowosci-ai`, never in the repo.
3. Other sessions work in this repo in parallel worktrees: never push or rebase a branch you did not create.
