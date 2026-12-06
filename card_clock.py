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
    def __init__(self, words: list[dict], keeps: list, edl: Path, plan: Path):  # keeps: (w0, w1) or plan rows [w0, w1, {"t0","t1"}]
        self.f = [w["offsets"]["from"] / 1000 for w in words]
        self.t = [w["offsets"]["to"] / 1000 for w in words]
        self.keeps = [(int(k[0]), int(k[1])) for k in keeps]
        # the plan's keeps may carry {"t0", "t1"} as a third item (build_edl): the words decide whether the EDL is this cut
        same = plan.exists() and [list(k[:2]) for k in json.loads(plan.read_text()).get("keeps") or []] == [list(k) for k in self.keeps]
        self.segs = json.loads(edl.read_text())["segments"] if same and edl.exists() else None

    @property
    def on_film(self) -> bool:
        return self.segs is not None

    def span(self, c: int) -> tuple[float, float]:
        """film (start, end) of the card starting at word c: to its keep's end. A card may start inside its keep, the words
        before it on the face (layout rhythm: D2/D5 2026-12-05 had every card back to back, one 47 s tile shot, refs 2-24 s):
        then it starts at the word's film time"""
        k = next((k for k in self.keeps if k[0] <= c <= k[1]), None)
        if k is None:
            raise ValueError(f"word {c}: in no keep (a card starts on a kept word): {self.keeps}")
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
        start = s0 if c == a else timeline.src2out(self.f[c], self.segs or [], False)
        if start >= e0:  # the word was cut away with the keep's tail: no film left for the card (code review midkeep, q2)
            raise ValueError(f"word {c}: cut from the film (its keep {a}-{b} ends at {e0:.2f} s): start the card on a kept word")
        return start, e0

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
        return round(sum(self.t[b] + pad - self.f[max(a, c)] for a, b in self.keeps if b >= c and a <= last), 2)
