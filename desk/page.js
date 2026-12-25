// every text goes through T(): the English text is the key, desk/lang/<language>.json holds the others
const LANG = window.DESK_TEXTS,
  LOCALE = LANG['locale'] || 'en-GB',
  T = (text, ...a) => String(LANG[text] ?? text).replace(/\{(\d)\}/g, (_, n) => a[n]);
document.documentElement.lang = LOCALE.slice(0, 2);
document.querySelectorAll('#top a').forEach(a => (a.textContent = T(a.textContent)));
const $ = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
};
const main = document.getElementById('m'),
  sid = (location.pathname.match(/^\/s\/([0-9a-f]{8})$/) || [])[1];
const mmss = (x, d = 1) => {
  const k = 10 ** d,
    t = Math.round(x * k) / k;
  return Math.floor(t / 60) + ':' + (t % 60).toFixed(d).padStart(d + 3, '0');
};
const SPEEDS = [1, 1.25, 1.5, 1.75, 2],
  FRAME = 1 / 30,
  JUMP = 5;
let speed = 1;
try {
  const v = +localStorage.getItem('desk.speed');
  if (SPEEDS.includes(v)) speed = v;
} catch {
  // a browser that keeps nothing: the speed starts at 1x
}
const ICON = { play: 'M8 5v14l11-7z', pause: 'M7 5h4v14H7zM13 5h4v14h-4z' };
const TAGKEY = { robot: 'r', 'wrong accent': 'w', stutter: 'u', 'cut-off end': 'e', super: 's' };
let set,
  at = 0,
  cur = null,
  takes = [],
  msg,
  box = null,
  summary = false,
  fixing = false;

async function call(url, body) {
  // two minutes: agreeing to a film of several GB compares it first; without an end a stuck desk would swallow every later key
  const r = await fetch(url, {
    signal: AbortSignal.timeout(120000),
    ...(body && { method: 'POST', body: JSON.stringify(body) }),
  });
  const d = await r.json();
  if (!r.ok) throw new Error(T(d.error || r.status));
  return d;
}
function say(text, bad) {
  if (!msg) return;
  msg.textContent = text;
  msg.className = bad ? 'bad' : '';
}
// nothing moves on before the server has the verdict: a lost one would look like a given one
let line = Promise.resolve();
// one after the other: a key pressed while the last one is being saved waits, it is not lost
const mark = body => (line = line.then(() => send(body)));
async function send(body) {
  try {
    const r = await call('/api/' + sid + '/mark', body);
    set.rows = r.rows;
    set.state = r.state;
    return true;
  } catch (e) {
    say(T('NOT SAVED: {0}. Try again.', e.message), true);
    return false;
  }
}
const rowsOf = id => set.rows.filter(r => r.sample === id),
  samplesOf = item => set.samples.filter(s => (s.pair || s.id) === item);
const letter = s => 'AB'[samplesOf(s.pair).indexOf(s)],
  nameOf = s => (s.pair ? letter(s) + ': ' + s.label : s.label);

function icon(name) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'),
    p = document.createElementNS(s.namespaceURI, 'path');
  s.setAttribute('viewBox', '0 0 24 24');
  s.setAttribute('aria-hidden', 'true');
  p.setAttribute('d', ICON[name]);
  s.append(p);
  return s;
}

// how far it is, and the marks of remarks and of what was fixed
function drawBar(t, from) {
  const { s, m } = t;
  const len = Math.max(t.to() - from, 0.01);
  t.fill.style.width = Math.min(100, Math.max(0, ((m.currentTime - from) / len) * 100)) + '%';
  // a film standing still shows hundredths: remarks are about single frames
  t.clock.textContent = mmss(Math.max(m.currentTime, from), s.video && m.paused ? 2 : 1) + ' / ' + mmss(t.to());
  t.bar.querySelectorAll('u').forEach(u => u.remove());
  (s.publish?.fixed || [])
    .filter(f => f.second != null)
    .forEach(f =>
      t.bar.append(
        $('u', {
          className: 'fix',
          title: T('Fixed: {0}', f.done),
          style: 'left:' + Math.min(100, Math.max(0, ((f.second - from) / len) * 100)) + '%',
        }),
      ),
    );
  rowsOf(s.id)
    .filter(r => r.second != null)
    .forEach(r =>
      t.bar.append($('u', { title: r.remark || T(r.verdict), style: 'left:' + ((r.second - from) / len) * 100 + '%' })),
    );
}

// what the player does, told to the button and the bar; a part ends where it was cut
function followPlayer(t, from) {
  const { s, m } = t;
  const step = () => {
    if (s.end != null && m.currentTime >= s.end) {
      m.pause();
      t.over = true;
    }
    t.draw();
    if (!m.paused) requestAnimationFrame(step);
  };
  m.addEventListener('play', () => {
    t.face();
    requestAnimationFrame(step);
  });
  m.addEventListener('pause', () => {
    t.face();
    t.draw();
  });
  m.addEventListener('ended', () => {
    t.over = true;
    t.face();
    t.draw();
  });
  m.addEventListener('loadedmetadata', () => {
    if (from && m.currentTime < from) m.currentTime = from;
    t.draw();
  });
  m.addEventListener('seeked', t.draw);
  m.addEventListener('error', () => say(T('Cannot play: {0}', nameOf(s)), true));
  t.bar.onclick = e => {
    const r = t.bar.getBoundingClientRect();
    pick(t);
    t.seek(from + ((e.clientX - r.left) / r.width) * (t.to() - from));
  };
}

function Take(s) {
  const m = $(s.video ? 'video' : 'audio', {
      src: '/media/' + set.id + '/' + s.id,
      preload: 'auto',
      playsInline: true,
    }),
    t = { s, m, over: false };
  m.volume = s.volume;
  m.preservesPitch = true;
  m.defaultPlaybackRate = m.playbackRate = speed;
  const from = s.start ?? 0;
  t.to = () => s.end ?? (isFinite(m.duration) ? m.duration : 0);
  t.btn = $('button', {
    className: 'play',
    onclick: () => {
      pick(t);
      toggle();
    },
  });
  t.fill = $('b');
  t.bar = $('div', { className: 'bar' }, $('i'), t.fill);
  t.clock = $('small', {}, '');
  t.box = $(
    'section',
    { className: 'take' },
    $('h2', {}, nameOf(s)),
    $(
      'p',
      {},
      s.gone
        ? T('This recording is no longer on the disk.')
        : (s.changed ? T('Careful: the file changed after it was prepared. ') : '') + s.note,
    ),
    ...(s.video ? [m] : []),
    t.btn,
    t.bar,
    t.clock,
  );
  if (!s.video) t.box.append(m);
  t.face = () => {
    const on = !m.paused;
    t.btn.replaceChildren(icon(on ? 'pause' : 'play'));
    t.btn.setAttribute('aria-label', T(on ? 'Pause {0}' : 'Play {0}', nameOf(s)));
  };
  t.draw = () => drawBar(t, from);
  t.start = async again => {
    if (s.gone) return;
    if (again || t.over || m.currentTime < from || m.currentTime >= t.to() - 0.02) m.currentTime = from;
    t.over = false;
    try {
      await m.play();
    } catch (e) {
      if (e.name !== 'AbortError')
        say(
          e.name === 'NotAllowedError' ? T('Press space to listen.') : T('Cannot play: {0}', e.message),
          e.name !== 'NotAllowedError',
        );
    }
  };
  // to a second of the file, kept inside the played part
  t.seek = x => {
    if (s.gone) return;
    const end = t.to();
    t.over = false;
    m.currentTime = Math.max(from, end ? Math.min(x, end - 0.001) : x);
  };
  if (s.video)
    m.onclick = () => {
      pick(t);
      toggle();
    };
  // the moment of a remark: where the recording stands; after the end it is about the whole recording
  t.second = () => (t.over || m.currentTime <= from ? null : m.currentTime);
  followPlayer(t, from);
  t.box.addEventListener('pointerdown', () => pick(t));
  t.face();
  return t;
}

function pick(t) {
  if (cur && cur !== t) cur.m.pause();
  cur = t;
  takes.forEach(x => x.box.classList.toggle('cur', x === t && takes.length > 1));
  paint();
}
function toggle() {
  if (!cur) return;
  cur.m.paused ? cur.start() : cur.m.pause();
}
function listen(i) {
  const t = takes[i];
  if (!t) return;
  const same = cur && cur !== t && t.to() > 30 ? cur.m.currentTime : null;
  pick(t);
  if (same != null && same < t.to()) {
    t.m.currentTime = same;
    t.over = false;
    t.start();
  } else t.start(true);
}

let paint = () => {};
function key(label, k, fn, cls = '') {
  const b = $(
    'button',
    {
      onclick: () => {
        fn();
        b.blur();
      },
      className: cls,
    },
    label,
  );
  if (k) b.append($('kbd', {}, k));
  return b;
}

function setSpeed(v) {
  speed = v;
  try {
    localStorage.setItem('desk.speed', v);
  } catch {
    // a browser that keeps nothing: the speed holds until the page is closed
  }
  takes.forEach(t => (t.m.defaultPlaybackRate = t.m.playbackRate = v));
  paint();
}
const faster = step => setSpeed(SPEEDS[Math.min(SPEEDS.length - 1, Math.max(0, SPEEDS.indexOf(speed) + step))]);
function jump(s, second) {
  const t = takes.find(t => t.s.id === s.id);
  pick(t);
  t.seek(second);
}
// the whole box, not the bare film: the bar with the marks and the speed stay in sight
function fullscreen() {
  if (document.fullscreenElement) return void document.exitFullscreen();
  takes[0].box.requestFullscreen().catch(e => say(T('No full screen: {0}', e.message), true));
}
// a line that leads to its place; one about the whole recording is plain text
function place(s, second, text, ...more) {
  return second == null
    ? $('span', {}, text, ...more)
    : $(
        'button',
        {
          className: 'jump',
          onclick: e => {
            jump(s, second);
            e.currentTarget.blur();
          },
        },
        mmss(second) + ' · ' + text,
        ...more,
      );
}
const inTime = (a, b) => (a.second ?? -1) - (b.second ?? -1);

function speedControls(withScreen) {
  const speeds = SPEEDS.map(v => key(v + 'x', '', () => setSpeed(v))),
    speedRow = $(
      'div',
      { className: 'speed' },
      $('small', {}, T('Speed')),
      ...speeds,
      $('kbd', { title: T('slower') }, '['),
      $('kbd', { title: T('faster') }, ']'),
    );
  speedRow.setAttribute('role', 'group');
  speedRow.setAttribute('aria-label', T('Playback speed'));
  if (withScreen) speedRow.append(key(T('Full screen'), 'F', fullscreen));
  return { speeds, speedRow };
}

// what was asked for and what was done, in the order of the film
function fixedList(s) {
  return $(
    'section',
    { className: 'fixed' },
    $('h3', {}, T('What was fixed since the last version')),
    $(
      'ul',
      {},
      ...[...s.publish.fixed]
        .sort(inTime)
        .map(f => $('li', {}, place(s, f.second, f.remark, $('small', {}, T('Done: {0}', f.done))))),
    ),
  );
}

function withdrawnNote() {
  return $(
    'p',
    { className: 'warn' },
    T('This question was withdrawn, nobody waits for the answer. '),
    $('a', { href: '/' }, T('The current list')),
  );
}

function remarkLines(list, pair) {
  return list
    .flatMap(s =>
      rowsOf(s.id)
        .filter(r => r.kind === 'remark')
        .map(r => ({ s, ...r })),
    )
    .sort(inTime)
    .map(r =>
      $(
        'li',
        {},
        pair ? letter(r.s) + ' · ' : '',
        place(r.s, r.second, r.remark),
        $(
          'button',
          {
            onclick: async () => {
              if (await mark({ sample: r.s.id, kind: 'remove', value: r.remark, time: r.time })) paint();
            },
          },
          T('Remove'),
        ),
      ),
    );
}

// leaving full screen drops the focus, so the box takes it again once the screen is back
function openRemark(remark) {
  if (document.fullscreenElement)
    document.exitFullscreen().then(() => {
      if (box) box.el.focus();
    });
  if (box && remark.value.trim()) return remark.focus(); // a started remark keeps its recording and its second
  cur.m.pause();
  const second = cur.second(),
    whose = cur.s.id;
  remark.hidden = false;
  remark.focus();
  box = {
    el: remark,
    save: async () => {
      const v = remark.value.trim();
      if (remark.readOnly) return false;
      remark.readOnly = true;
      const saved = !v || (await mark({ sample: whose, kind: 'remark', value: v, second }));
      remark.readOnly = false;
      if (!saved) return false;
      remark.value = '';
      remark.hidden = true;
      remark.blur();
      box = null;
      if (v) say(T('Saved: {0}', (second != null ? mmss(second) + ' ' : '') + v));
      paint();
      return true;
    },
    drop: () => {
      remark.value = '';
      remark.hidden = true;
      remark.blur();
      box = null;
    },
  };
  say(second != null ? T('Remark at {0}', mmss(second)) : T('Remark on the whole recording'));
}

// what a person can say about a sample or a pair; paint() shows what was said already
function sampleControls(item, list) {
  const pair = list.length > 1;
  const scores = [1, 2, 3, 4, 5].map(n => key(String(n), '', () => score(n)));
  const tags = set.tags.map(name => key(T(name), TAGKEY[name].toUpperCase(), () => tag(name)));
  const options = pair ? [list[0].id, list[1].id, ...set.both] : [];
  const labels = [T('A is better'), T('B is better'), T('both good'), T('both bad')];
  const choice = options.map((value, n) => key(labels[n], '←→↑↓'[n], () => choose(value)));
  const keys = buttons => $('div', { className: 'keys' }, ...buttons);
  return {
    top: pair ? [$('h3', {}, T('Which one is better?')), keys(choice)] : [],
    rest: remarkKey => [
      $('h3', {}, T(pair ? 'Mark for the highlighted one (if you like)' : 'Mark from 1 (bad) to 5 (great)')),
      keys(scores),
      $('h3', {}, T('What you hear')),
      keys([...tags, remarkKey]),
    ],
    paint() {
      const said = cur ? rowsOf(cur.s.id) : [];
      const picked = rowsOf(item).find(r => r.kind === 'choice');
      const has = (kind, verdict) => said.some(r => r.kind === kind && r.verdict === verdict);
      scores.forEach((button, n) => press(button, has('score', n + 1)));
      tags.forEach((button, n) => press(button, has('tag', set.tags[n])));
      choice.forEach((button, n) => press(button, !!picked && picked.verdict === options[n]));
    },
  };
}

// a finished film: agree to it, or say what to fix
function filmControls(film) {
  const agree = key(T('Go, publish: {0}', film.publish.when), 'G', () => decide(), 'go');
  return {
    agree,
    paint() {
      const said = rowsOf(film.id).some(r => r.kind === 'decision');
      agree.firstChild.textContent = T(said ? 'Agreed, take it back: {0}' : 'Go, publish: {0}', film.publish.when);
    },
  };
}

function keysHelp(pair, video) {
  const parts = [T('Space: play or pause.'), T(pair ? 'A and B: listen to that one.' : '← → by 5 s.')];
  if (video) parts.push(T(', . by one frame when paused.'));
  return $('small', {}, [...parts, T('[ ] speed. All are equally loud.')].join(' '));
}

function remarkField() {
  const field = $('textarea', {
    placeholder: T('What do you hear? Enter saves, Esc drops it.'),
    hidden: true,
    maxLength: 2000,
  });
  field.setAttribute('aria-label', T('Remark on the recording'));
  return field;
}

function questionHead() {
  const back = at ? [key(T('Previous'), 'P', () => go(-1))] : [];
  const where = $('nav', {}, $('small', {}, T('{0} of {1}', at + 1, set.items.length)), ...back);
  return [...(set.state === 'withdrawn' ? [withdrawnNote()] : []), where, $('h1', {}, set.question)];
}

function leaveQuestion() {
  takes.forEach(t => {
    t.m.pause();
    t.m.removeAttribute('src');
    t.m.load();
  });
  summary = false;
  box = null;
  cur = null;
}

// one question: a sample, a pair or a finished film
function show(i, auto) {
  leaveQuestion();
  at = i;
  const list = samplesOf(set.items[at]);
  const pair = list.length > 1;
  const film = !pair && list[0].publish ? list[0] : null;
  takes = list.map(Take);
  msg = $('div', { id: 'msg', role: 'status' });
  const notes = $('ul');
  const remark = remarkField();
  const write = () => openRemark(remark);
  const next = key(T('Next'), 'Enter', () => go(1), film ? '' : 'go');
  const { speeds, speedRow } = speedControls(!!film);
  const controls = film ? filmControls(film) : sampleControls(set.items[at], list);
  const help = keysHelp(pair, list[0].video);
  if (film) {
    takes[0].box.append(speedRow);
    const keys = $('div', { className: 'keys' }, controls.agree, key(T('Fix'), 'T', write), next);
    const fixed = film.publish.fixed ? [fixedList(film)] : [];
    const right = $(
      'div',
      {},
      ...fixed,
      filmCard(film),
      $('h3', {}, T('What about this film?')),
      keys,
      remark,
      msg,
      notes,
    );
    const player = $('div', { className: 'takes' }, takes[0].box);
    main.replaceChildren(...questionHead(), help, $('div', { className: 'desk' }, player, right));
  } else {
    const players = $('div', { className: 'takes', style: 'margin-top:14px' }, ...takes.map(t => t.box));
    const rest = controls.rest(key(T('own remark'), 'T', write));
    const foot = $('nav', {}, next);
    main.replaceChildren(
      ...questionHead(),
      help,
      players,
      speedRow,
      ...controls.top,
      ...rest,
      remark,
      msg,
      notes,
      foot,
    );
  }
  paint = () => {
    controls.paint();
    speeds.forEach((button, n) => press(button, SPEEDS[n] === speed));
    notes.replaceChildren(...remarkLines(list, pair));
    takes.forEach(t => t.draw());
  };
  show.note = write;
  pick(takes[0]);
  if (auto) cur.start(true);
}
function press(b, on) {
  b.classList.toggle('on', on);
  b.setAttribute('aria-pressed', on);
}

// a finished film: he agrees to this file at this time, or says what to fix
function filmCard(s) {
  const p = s.publish;
  return $(
    'section',
    { className: 'film' },
    ...(p.cover ? [$('img', { src: '/cover/' + set.id + '/' + s.id, alt: T('Cover of the film') })] : []),
    $(
      'div',
      {},
      $('h2', {}, p.title),
      $('p', {}, T('When: {0}', p.when)),
      $('details', {}, $('summary', {}, T('Description under the film')), $('p', {}, p.description)),
    ),
  );
}
async function decide() {
  const t = cur;
  if (!t.s.publish) return;
  // the time he agrees to stands beside the button: it has to be in sight
  if (document.fullscreenElement) {
    document.exitFullscreen();
    return say(T('Check the time beside the button and press G again.'));
  }
  // saved after the consent it would cancel it without a word
  if (box) {
    if (box.el.value.trim()) {
      box.el.focus();
      return say(T('There is an unsaved remark: Enter saves, Esc drops it. Nothing agreed yet.'), true);
    }
    box.drop();
  }
  const here = at;
  const had = rowsOf(t.s.id).some(r => r.kind === 'decision');
  // what is meant goes along, not "the other way round": in an old tab a bare toggle would agree when the button says take back
  if (await mark({ sample: t.s.id, kind: 'decision', value: had ? 'take back' : 'publish' })) {
    paint();
    const on = rowsOf(t.s.id).some(r => r.kind === 'decision');
    say(on ? T('Saved: to be published {0}', t.s.publish.when) : T('Taken back, nothing will be published'));
    if (on) onward(here);
  }
}

const single = () => takes.length === 1;
// after a verdict to the next one, unless the person has gone there already
const onward = from => at === from && !summary && go(1);
async function score(n) {
  const t = cur,
    here = at;
  if (await mark({ sample: t.s.id, kind: 'score', value: n })) {
    paint();
    say(T('{0}: {1} of 5', nameOf(t.s), n));
    if (single()) onward(here);
  }
}
async function tag(v) {
  const t = cur,
    here = at,
    second = v === 'super' ? null : t.second();
  if (await mark({ sample: t.s.id, kind: 'tag', value: v, second })) {
    paint();
    const on = rowsOf(t.s.id).some(r => r.kind === 'tag' && r.verdict === v);
    say(nameOf(t.s) + ': ' + (on ? T(v) + (second != null ? ' @ ' + mmss(second) : '') : T('taken back: {0}', T(v))));
    if (on && v === 'super' && single()) onward(here);
  }
}
async function choose(v) {
  const here = at;
  if (await mark({ sample: set.items[at], kind: 'choice', value: v })) {
    paint();
    onward(here);
  }
}
async function go(step) {
  if (box && !(await box.save())) return;
  const i = at + step;
  if (fixing) return end();
  if (i < 0) return;
  if (i < set.items.length) return show(i, step > 0);
  end();
}

const words = r =>
  r.kind === 'remark'
    ? r.remark
    : r.kind === 'decision'
      ? T('Agreed, to be published {0}', set.samples.find(s => s.id === r.sample).publish.when)
      : r.kind === 'score'
        ? T('{0} of {1}', r.verdict, 5)
        : r.kind === 'choice' && set.samples.some(s => s.id === r.verdict)
          ? T('better: {0}', nameOf(set.samples.find(s => s.id === r.verdict)))
          : T(r.verdict);
async function end() {
  const ok = await mark({ kind: 'done' });
  if (!ok) return;
  takes.forEach(t => t.m.pause());
  results();
}
function results() {
  summary = true;
  fixing = false;
  const left = set.items.filter(i => !rowsOf(i).length);
  msg = $('div', { id: 'msg', role: 'status' });
  main.replaceChildren(
    $(
      'h1',
      {},
      T(
        left.length === set.items.length
          ? 'Nothing judged yet'
          : left.length
            ? 'Saved, but not everything has a verdict'
            : 'Done, everything is judged',
      ),
    ),
    $(
      'p',
      {},
      T(
        left.length === set.items.length
          ? 'The question still waits for you.'
          : 'Whoever asked reads it from here. You can still change a verdict.',
      ),
    ),
    $('small', {}, set.question),
    $(
      'ul',
      {},
      ...set.items.map((item, i) => {
        const list = samplesOf(item),
          all = [
            ...(list.length > 1 ? rowsOf(item) : []),
            ...list.flatMap(s => rowsOf(s.id).map(r => ({ ...r, who: list.length > 1 ? letter(s) + ' ' : '' }))),
          ];
        all.sort(inTime);
        return $(
          'li',
          {},
          (list.length > 1 ? item : nameOf(list[0])) +
            ': ' +
            (all
              .map(r => (r.who || '') + words(r) + (r.second != null ? ' (' + mmss(r.second) + ')' : ''))
              .join(', ') || T('no verdict')),
          $(
            'button',
            {
              onclick: () => {
                fixing = true;
                show(i, false);
              },
            },
            T(all.length ? 'Change' : 'Judge'),
          ),
        );
      }),
    ),
    msg,
    $('p', {}, $('a', { href: '/' }, T('Other recordings to judge'))),
  );
  offerNext(!left.length);
}
// many short films in a row: the next waiting one is one Enter away, a film after a film
async function offerNext(ready) {
  const film = !!set.samples[0].publish,
    wait = (await call('/api/sets').catch(error => (console.error(error), []))).filter(
      s => s.state === 'waiting' && s.id !== set.id,
    );
  const next = wait.find(s => !!s.film === film) || wait[0];
  if (!next || !summary || document.getElementById('next')) return;
  const a = $('a', { id: 'next', href: '/s/' + next.id, className: 'go' }, T('Next: {0}', next.question));
  main.querySelector('ul').before($('p', {}, a, $('small', {}, ' ' + T('waiting: {0}', wait.length))));
  if (ready) a.focus();
}

window.addEventListener('beforeunload', e => {
  if (box && box.el.value.trim()) {
    e.preventDefault();
    e.returnValue = '';
  }
});
window.addEventListener(
  'keydown',
  e => {
    if (!set || e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return;
    if (box && document.activeElement === box.el) {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        box.save();
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        box.drop();
      }
      return;
    }
    if (summary) return;
    if (e.repeat && !['ArrowLeft', 'ArrowRight', ',', '.'].includes(e.key)) return;
    const k = e.key.toLowerCase(),
      pair = !single(),
      onButton = document.activeElement?.tagName === 'BUTTON';
    const arrows = {
        arrowleft: takes[0]?.s.id,
        arrowright: takes[1]?.s.id,
        arrowup: set.both[0],
        arrowdown: set.both[1],
      },
      t = Object.keys(TAGKEY).find(x => TAGKEY[x] === k);
    let hit = true;
    if (e.code === 'Space') toggle();
    else if (k === 'enter' && !onButton) go(1);
    else if (k === 'p') go(-1);
    else if (k === 't') show.note();
    else if (k === '[' || k === ']') faster(k === ']' ? 1 : -1);
    else if (!pair && (k === 'arrowleft' || k === 'arrowright')) {
      if (!e.repeat || !cur.m.seeking) cur.seek(cur.m.currentTime + (k === 'arrowright' ? JUMP : -JUMP));
    } else if ((k === ',' || k === '.') && cur.s.video) {
      if (cur.m.paused && (!e.repeat || !cur.m.seeking)) cur.seek(cur.m.currentTime + (k === '.' ? FRAME : -FRAME));
    } else if (takes[0]?.s.publish) {
      if (k === 'g') decide();
      else if (k === 'f') fullscreen();
      else hit = false;
    } else if (k >= '1' && k <= '5') score(+k);
    else if (t) tag(t);
    else if (pair && (k === 'a' || k === 'b')) listen(k === 'a' ? 0 : 1);
    else if (pair && k in arrows) choose(arrows[k]);
    else hit = false;
    if (hit) e.preventDefault();
  },
  true,
);

// the list keeps itself fresh, so one open tab is enough; drawn again only when something changed
let shown = '';
const day = t =>
  t ? new Date(t).toLocaleString(LOCALE, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '';
// the queue of work: what is made now and next, with the reference to watch or the text to read before it is made; a remark goes to the session
let draft = {},
  only = '',
  where = '';
const chip = name => (name ? $('span', { className: 'chip' }, name) : '');

// one of the names, or all of them ('')
function filterButtons(names, chosen, all, choose) {
  return names.map(name => {
    const b = $(
      'button',
      {
        onclick: () => {
          choose(name);
          shown = '';
          home();
        },
      },
      name || all,
    );
    press(b, chosen === name);
    return b;
  });
}

function workItem(i, n) {
  const more = [];
  if (i.link)
    more.push(
      $(
        'p',
        {},
        T('Reference: '),
        $('a', { href: i.link, target: '_blank', rel: 'noopener noreferrer' }, i.link_title || i.link),
      ),
    );
  if (i.text) {
    const d = $(
      'details',
      { open: !!draft[i.id]?.open },
      $('summary', {}, T('Text to read')),
      $('p', { className: 'read' }, i.text),
    );
    d.ontoggle = () => {
      (draft[i.id] ??= {}).open = d.open;
    };
    more.push(d);
  }
  i.remarks.forEach(r => more.push($('p', { className: 'mine' }, T('Your remark: {0}', r.remark))));
  const field = $('textarea', {
      placeholder: T('What to change before it is made?'),
      value: draft[i.id]?.text || '',
    }),
    out = $('span', { className: 'dim' });
  field.setAttribute('aria-label', T('Remark: {0}', i.title));
  field.oninput = () => {
    (draft[i.id] ??= {}).text = field.value;
  };
  const send = $(
    'button',
    {
      onclick: async () => {
        if (!field.value.trim()) return field.focus();
        send.disabled = true;
        try {
          await call('/api/queue', { id: i.id, remark: field.value });
          draft[i.id].text = '';
          field.value = '';
          shown = '';
          await home();
        } catch (e) {
          out.textContent = T('Not saved: {0}', e.message);
        }
        send.disabled = false;
      },
    },
    T('Send the remark'),
  );
  const w = $(
    'details',
    { open: !!draft[i.id]?.write },
    $('summary', {}, T('Add a remark')),
    field,
    $('p', {}, send, ' ', out),
  );
  w.ontoggle = () => {
    (draft[i.id] ??= {}).write = w.open;
  };
  more.push(w);
  return $(
    'li',
    {},
    chip(i.series),
    $('strong', {}, n + 1 + '. ' + i.title),
    $('small', {}, ' · ' + i.state + (i.eta ? ' · ' + i.eta : '')),
    ...more,
  );
}

function plannedView(q, dates, pickSeries) {
  return [
    $('h1', {}, T('Planned: {0}', dates.length)),
    $('div', { className: 'keys' }, ...pickSeries),
    $(
      'div',
      { className: 'keys' },
      ...filterButtons(['', ...new Set(q.calendar.map(d => d.place))], where, T('All places'), name => (where = name)),
    ),
    ...[...new Set(dates.map(d => d.when.slice(0, 10)))].flatMap(on => [
      $(
        'h3',
        {},
        new Date(on + 'T12:00').toLocaleDateString(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' }),
      ),
      $(
        'ul',
        {},
        ...dates
          .filter(d => d.when.startsWith(on))
          .map(d =>
            $(
              'li',
              {},
              $('span', { className: 'place ' + (d.place === 'LinkedIn' ? 'li' : 'yt') }, d.place),
              $('small', {}, d.when.slice(11) + ' · ' + d.kind + ' '),
              d.title,
              ' ',
              chip(d.series),
            ),
          ),
      ),
    ]),
    $('p', { className: 'dim' }, T('As of {0}', day(q.updated))),
  ];
}

function queueView(q, works, pickSeries) {
  return [
    $('h1', {}, T('Queue of work')),
    $('p', { className: 'dim' }, T('In order: what is made now and what comes next. As of {0}', day(q.updated))),
    $('div', { className: 'keys' }, ...pickSeries),
    ...[
      ['now', T('Being made now')],
      ['next', T('Up next')],
      ['later', T('Not started')],
    ].flatMap(([stage, title]) => {
      const part = works.filter(([i]) => i.stage === stage);
      return part.length
        ? [
            $('h3', { className: 'stage ' + stage }, title + ': ' + part.length),
            $('ul', { className: 'work ' + stage }, ...part.map(([i, n]) => workItem(i, n))),
          ]
        : [];
    }),
  ];
}

function work(q, plan) {
  const all = [...new Set((plan ? q.calendar : q.items).map(i => i.series).filter(Boolean))];
  if (!all.includes(only)) only = '';
  const mine = i => !only || i.series === only;
  const pickSeries = filterButtons(['', ...all], only, T('All series'), name => (only = name));
  const dates = q.calendar.filter(d => mine(d) && (!where || d.place === where)),
    works = q.items.map((i, n) => [i, n]).filter(([i]) => mine(i));
  return plan ? plannedView(q, dates, pickSeries) : queueView(q, works, pickSeries);
}
// the week: the moments that need a person stand out, the machines are quiet
function week(q) {
  const days = [...new Set(q.week.map(r => r.day))];
  return [
    $('h1', {}, T('Plan of the week')),
    $('p', { className: 'dim' }, T('The hours are an estimate. As of {0}', day(q.updated))),
    ...days.flatMap(on => [
      $(
        'h3',
        {},
        new Date(on + 'T12:00').toLocaleDateString(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' }),
      ),
      $(
        'ul',
        {},
        ...q.week
          .filter(r => r.day === on)
          .map(r =>
            $(
              'li',
              { className: r.lane === 'you' ? 'you' : '' },
              $('span', { className: 'lane' }, r.lane === 'you' ? T('You') : r.lane),
              $('small', {}, (r.lane === 'you' ? T('from {0}', r.time) : r.time) + ' · '),
              $('strong', {}, r.title),
              ' · ' + r.what,
            ),
          ),
      ),
    ]),
  ];
}
// the bar on top is on every page, also beside a film: the current view, and how much waits
const VIEWS = ['judge', 'queue', 'week', 'planned', 'judged'],
  view = () => (VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'judge');
function topBar(waiting) {
  document.querySelectorAll('#top a[data-view]').forEach(a => {
    const name = a.dataset.view;
    if (!sid && name === view()) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
    if (name === 'judge') {
      a.querySelector('b')?.remove();
      if (waiting) a.append($('b', {}, waiting));
    }
  });
}
addEventListener('hashchange', () => {
  if (!sid) {
    shown = '';
    home();
  }
});
let version;
async function home() {
  const [all, q] = await Promise.all([call('/api/sets'), call('/api/queue')]);
  version ??= q.page;
  if (q.page !== version && !Object.values(draft).some(d => d.text)) return void location.reload();
  const now = JSON.stringify([view(), all, q]);
  if (now === shown || (shown && document.activeElement?.tagName === 'TEXTAREA')) return;
  shown = now;
  const wait = all.filter(s => s.state === 'waiting'),
    done = all.filter(s => s.state === 'done').sort((a, b) => String(b.judged).localeCompare(String(a.judged)));
  document.title = (wait.length ? '(' + wait.length + ') ' : '') + T('Review desk');
  const row = (s, more) => $('li', {}, $('a', { href: '/s/' + s.id }, s.question), $('small', {}, more));
  const group = (title, list, more) =>
    list.length ? [$('h3', {}, title), $('ul', {}, ...list.map(s => row(s, more(s))))] : [];
  const waiting = s =>
    ' · ' +
    T('recordings: {0}', s.count) +
    (s.remarks ? ' · ' + T('remarks saved, not handed in yet: {0}', s.remarks) : '');
  topBar(wait.length);
  if (view() === 'queue' || view() === 'planned') return void main.replaceChildren(...work(q, view() === 'planned'));
  if (view() === 'week') return void main.replaceChildren(...week(q));
  if (view() === 'judged')
    return void main.replaceChildren(
      $('h1', {}, T('Judged')),
      $('ul', {}, ...done.map(s => row(s, ' · ' + T(s.result, s.remarks) + ' · ' + day(s.judged)))),
    );
  main.replaceChildren(
    $('h1', {}, T(wait.length ? 'To judge' : 'Nothing waits for you')),
    ...group(
      T('Films waiting for a go'),
      wait.filter(s => s.film),
      waiting,
    ),
    ...group(
      T('Samples of voice and picture'),
      wait.filter(s => !s.film),
      waiting,
    ),
    ...(wait.length ? [] : [$('p', {}, $('a', { href: '/#queue' }, T('See what is being made now')))]),
  );
}
const keepFresh = () =>
  setInterval(
    () =>
      home().catch(error => {
        console.error(error);
        shown = '';
        main.replaceChildren(
          $('h1', {}, T('The desk does not answer')),
          $('p', {}, T('Trying again, the list comes back by itself.')),
        );
      }),
    5000,
  );
(async () => {
  try {
    if (!sid) {
      await home();
      return void keepFresh();
    }
    call('/api/sets')
      .then(l => topBar(l.filter(x => x.state === 'waiting').length))
      .catch(console.error);
    set = await call('/api/' + sid);
    document.title = T('To judge') + ': ' + set.question;
    if (set.state === 'done') return results();
    const first = set.items.findIndex(i => !rowsOf(i).length);
    show(Math.max(first, 0), false);
  } catch (e) {
    main.replaceChildren(
      $('h1', {}, T('Could not open it')),
      $('p', {}, e.message),
      $('a', { href: '/' }, T('List of recordings')),
    );
  }
})();
