"""card_clock.py: piece and card times of a short's gen.py in FILM seconds, not source seconds.

Short "bramka" i1 (2026-12-05): build_edl shortens long pauses inside a keep, so "source word time - card start" drifts later
after every shortened pause, and a card whose length is taken from the source runs into the next card (straznik / szlaban
0.26 s on screen together, szlaban / dwie_rzeczy 0.42 s). A gen.py builds its plan, build_edl cuts it, and the next gen.py run
reads that cut (edl.json) and times everything on the film (timeline.src2out). Pass 1 (no edl.json yet, or other keeps)
falls back to source times.

    clock = card_clock.Clock(words, keeps, edl_path, plan_path)
    clock.rel(card_word, word)  -> s from the card start to the word, on the film
    clock.dur(card_word, src_estimate) -> the card's length = its keep on the film
    clock.dur_over(card_word, last_keep_word) -> a card over several keeps: first keep's film start to the last one's end
"""
from __future__ import annotations

import json
from pathlib import Path

import timeline

SLACK = 0.5  # s: a piece with no word of any keep in it (pad only) still belongs to a keep this close


class Clock:
    def __init__(self, words: list[dict], keeps: list[tuple[int, int]], edl: Path, plan: Path):
        self.f = [w["offsets"]["from"] / 1000 for w in words]
        self.t = [w["offsets"]["to"] / 1000 for w in words]
        self.keeps = [tuple(k) for k in keeps]
        same = plan.exists() and json.loads(plan.read_text()).get("keeps") == [list(k) for k in self.keeps]
        self.segs = json.loads(edl.read_text())["segments"] if same and edl.exists() else None

    @property
    def on_film(self) -> bool:
        return self.segs is not None

    def span(self, c: int) -> tuple[float, float]:
        """film (start, end) of the keep that starts at word c"""
        k = next((k for k in self.keeps if k[0] == c), None)
        if k is None:
            raise ValueError(f"word {c}: no keep starts there (a card starts on its keep's first word): {self.keeps}")
        a, b = k
        acc, s0, e0 = 0.0, None, None
        for s in self.segs or []:
            L = timeline.piece_len(s, False)
            if self.owner(s) == (a, b):
                s0 = acc if s0 is None else s0
                e0 = acc + L
            acc += L
        if s0 is None or e0 is None:
            raise ValueError(f"keep {a}-{b}: no segment of edl.json lies in it (the cut is from other keeps: rerun build_edl)")
        return s0, e0

    def owner(self, s: dict) -> tuple[int, int] | None:
        """the keep a cut piece belongs to: the one its source span overlaps most (a fixed window around the keep took a short
        piece of the keep before it, review 2026-12-05); a piece overlapping none (pure pad) goes to the nearest within SLACK"""
        best, score = None, -SLACK
        for a, b in self.keeps:
            ov = min(s["out"], self.t[b]) - max(s["in"], self.f[a])
            if ov > score:
                best, score = (a, b), ov
        return best

    def rel(self, c: int, i: int, d: float = 0.0) -> float:
        if self.segs is None:
            return round(self.f[i] - self.f[c] + d, 2)
        return round(timeline.src2out(self.f[i], self.segs, False) - self.span(c)[0] + d, 2)

    def dur(self, c: int, src_estimate: float) -> float:
        if not self.on_film:
            return round(src_estimate, 2)
        a, b = self.span(c)
        return round(b - a, 3)

    def dur_over(self, c: int, last: int, pad: float = 0.05) -> float:
        """a card over the keeps starting at c .. last (D1 2026-12-05). Pass 1 adds the keeps' own source lengths: the source
        span from c to the end would count the words cut between the keeps, and the card overlaps the next one"""
        if self.on_film:
            return round(self.span(last)[1] - self.span(c)[0], 3)
        return round(sum(self.t[b] + pad - self.f[a] for a, b in self.keeps if c <= a <= last), 2)
