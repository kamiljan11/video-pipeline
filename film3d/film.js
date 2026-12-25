// The two things every scene page needs: the clock of the voice, and the captions.
//
//   Film.start({ end, draw(t), events: [[t, action, what], ...], cuts: [t, ...], cards: ["id", ...], texts: ["id", ...] })
//
// All times are on the written clock (script.json). draw(t) must set the whole picture for t and nothing else, so that any
// frame can be asked for in any order. The voice arrives as window.VOICE (browser.mjs puts it there before the page loads);
// without it the page plays on the written clock, for drawing the scene before there is a voice.
(function () {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const words = s => s.toLowerCase().split(/\s+/).map(w => w.replace(/[^\p{L}\p{N}]/gu, '')).filter(Boolean);

  function shown(el) {   // on screen: itself and everything around it
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.5) return false;
    }
    return true;
  }

  function toWritten(t, warp) {
    if (t <= warp[0][0]) return warp[0][1];
    for (let i = 1; i < warp.length; i++) {
      const [r0, w0] = warp[i - 1], [r1, w1] = warp[i];
      if (t <= r1) return r1 === r0 ? w1 : w0 + (w1 - w0) * (t - r0) / (r1 - r0);
    }
    return warp[warp.length - 1][1];
  }

  function toReal(w, warp) {   // the first moment the picture reaches w
    if (w <= warp[0][1]) return warp[0][0];
    for (let i = 1; i < warp.length; i++) {
      const [r0, w0] = warp[i - 1], [r1, w1] = warp[i];
      if (w <= w1 && w1 > w0) return r0 + (r1 - r0) * (w - w0) / (w1 - w0);
    }
    return warp[warp.length - 1][0];
  }

  function start({ end, draw, events = [], cuts = [], cards = [], texts = [] }) {
    const voice = window.VOICE ?? { length: end, warp: [[0, 0], [end, end]], captions: [] };
    const named = [...cards, ...texts].filter(id => !document.getElementById(id));
    if (named.length) throw new Error(`the scene names texts that are not on the page: ${named.join(', ')}`);
    const box = document.getElementById('caption');
    const caption = t => {
      const c = voice.captions.find(c => t >= c.from && t < c.to);
      // a card that already shows these words: the caption stays away, the viewer reads one text, not two
      const onCards = new Set(cards.map(id => document.getElementById(id)).filter(shown).flatMap(el => words(el.innerText)));
      const repeats = c && c.words.every(w => words(w.word).every(x => onCards.has(x)));
      box.style.visibility = c && !repeats ? 'visible' : 'hidden';
      box.replaceChildren(...(c ? c.words : []).flatMap((w, i) => {
        const span = document.createElement('span');
        span.textContent = w.word;
        if (t >= w.from) span.className = 'said';
        return i ? [' ', span] : [span];
      }));
    };
    window.FILM = {
      length: voice.length, cards, texts,
      events: events.map(([t, ...rest]) => [+toReal(t, voice.warp).toFixed(3), ...rest]).sort((a, b) => a[0] - b[0]),
      cuts: cuts.map(t => +toReal(t, voice.warp).toFixed(3)),
      seek(t) { draw(toWritten(t, voice.warp)); caption(t); },
    };
    window.FILM.seek(0);
  }

  // progress 0..1 of a move that starts at a and takes d seconds, slow at both ends
  const move = (t, a, d) => { const x = clamp((t - a) / d); return x * x * (3 - 2 * x); };
  window.Film = { start, move, clamp, shown, toWritten, toReal };
})();
