"""A film generator's defaults never overwrite what the plan already says: the plan is the one source of truth.

2026-11-23: the Dworak card generator (work folder build_gfx_podcast.py) wrote its SOUND dict over plan_long.json with
`P.update({... **SOUND})`. "music_db" set to -15 in the plan after dry6 went back to -10 on the next card rebuild, and
dry7 failed words_check sound in 6 places (music 4.8-9.0 dB under the voice). Generators call fill() instead.

    from plan_defaults import fill
    fill(P, SOUND, "build_gfx_podcast")   # keys the plan has stay; missing ones get the default; differences are said
"""
import sys


def fill(plan: dict, defaults: dict, who: str = "generator") -> dict:
    """plan keeps every key it has; a key it lacks gets the default. Prints each kept key whose default differs, so a
    changed default in the generator is seen, not silently ignored. Returns the plan (changed in place)."""
    for k, v in defaults.items():
        if k not in plan:
            plan[k] = v
        elif plan[k] != v:
            print(f"plan_defaults: {who}: plan keeps {k}={plan[k]!r} (default {v!r})", file=sys.stderr)
    return plan
