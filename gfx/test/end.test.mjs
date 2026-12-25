// node --test gfx/test/*.test.mjs   ("end" card: optional brand row = "logo" image + "logo_sub" line under the address)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs'; import os from 'os'; import path from 'path';
import { spawnSync, execFileSync } from 'child_process';

const GFX = path.resolve(import.meta.dirname, '..');
const made = [];
test.after(() => { for (const d of made) fs.rmSync(d, { recursive: true, force: true }); });
const noChrome = !fs.existsSync('/usr/bin/google-chrome') && 'no Chrome';

const logo = (work, color) => execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', `color=c=${color}:s=400x60`, '-frames:v', '1', path.join(work, 'logo #1 dir.png')]);
const render = (work, specs) => {
  const specFile = path.join(work, 'gfx_specs.json'); fs.writeFileSync(specFile, JSON.stringify(specs));
  const r = spawnSync('node', [path.join(GFX, 'render.mjs'), specFile, path.join(work, 'gfx')], { encoding: 'utf8', timeout: 120000 });
  return { r, gfx: path.join(work, 'gfx') };
};
const run = (specs, withLogo = true) => {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'end-')); made.push(work);
  if (withLogo) logo(work, 'red');
  return { work, ...render(work, specs) };
};
// pixels of one frame at t that are pure-ish red (the test logo); blue = the same check on the blue channel
const redPixels = (mov, t, ch = 0) => {
  const raw = execFileSync('ffmpeg', ['-v', 'error', '-ss', String(t), '-i', mov, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
    { maxBuffer: 64 * 1024 * 1024 });
  let n = 0;
  for (let i = 0; i < raw.length; i += 4) if (raw[i + ch] > 200 && raw[i + (ch + 1) % 3] < 60 && raw[i + (ch + 2) % 3] < 60 && raw[i + 3] > 200) n++;
  return n;
};
const card = { id: 'end', type: 'end', text: 'Dzięki', sub: 'example.com', dur: 3 };  // brand row fully in at 1.1 s; the card fades out at its end

test('"logo" puts the image (path relative to the specs file) under the address, "logo_sub" under it', { skip: noChrome }, () => {
  const { r, gfx } = run([{ ...card, logo: 'logo #1 dir.png', logo_sub: 'brand.example' }, { ...card, id: 'plain' }]);
  assert.equal(r.status, 0, r.stderr);
  const n = redPixels(path.join(gfx, 'end.mov'), 1.6);
  assert.ok(n > 0.8 * 640 * 96, `logo drawn 96 px high (400x60 -> 640x96), got ${n} red pixels`);
  assert.equal(redPixels(path.join(gfx, 'plain.mov'), 1.6), 0);  // no "logo": the end card as before
});

test('a new logo file under the same name renders the card again, an unchanged one does not', { skip: noChrome }, () => {
  const specs = [{ ...card, logo: 'logo #1 dir.png' }];
  const { work, gfx } = run(specs);
  const mov = path.join(gfx, 'end.mov'), first = fs.statSync(mov).mtimeMs;
  assert.equal(render(work, specs).r.status, 0);
  assert.equal(fs.statSync(mov).mtimeMs, first);  // same spec, same logo bytes: kept
  logo(work, 'blue');
  assert.equal(render(work, specs).r.status, 0);
  assert.ok(redPixels(mov, 1.6, 2) > 0.8 * 640 * 96, 'the blue logo is in the new render');
});

test('a logo file that is not there stops the render with its name', { skip: noChrome }, () => {
  const { r } = run([{ ...card, logo: 'missing.png' }], false);
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /FAILED gfx end: logo .*missing\.png not found/);
});

// alpha of the frame's pixel at (x, y) at t (rgba)
const alphaAt = (mov, t, x, y) => {
  const raw = execFileSync('ffmpeg', ['-v', 'error', '-ss', String(t), '-i', mov, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
    { maxBuffer: 64 * 1024 * 1024 });
  return raw[(y * 1080 + x) * 4 + 3];
};

test('"over_face": the 9:16 end card leaves the top of the frame clear (the face shows), without it the board covers it (NOTES_LOG 149)',
  { skip: noChrome }, () => {
    const { r, gfx } = run([{ ...card, id: 'over', canvas: 'v', over_face: true }, { ...card, id: 'board', canvas: 'v' }], false);
    assert.equal(r.status, 0, r.stderr);
    assert.ok(alphaAt(path.join(gfx, 'over.mov'), 1.6, 540, 300) < 30, 'over the face: the top is see-through');
    assert.ok(alphaAt(path.join(gfx, 'board.mov'), 1.6, 540, 300) > 200, 'the plain card is an opaque board');
    assert.ok(alphaAt(path.join(gfx, 'over.mov'), 1.6, 540, 1800) > 150, 'the scrim under the words is dark');
  });

test('"safe_h" outside 300..1700 or not on a 9:16 full web card stops the render by name, before any page is captured', () => {
  for (const [extra, why] of [[{ canvas: 'v', layout: 'full', safe_h: 200 }, 'below 300'], [{ canvas: 'v', layout: 'split', safe_h: 900 }, 'split'],
    [{ safe_h: 900 }, '16:9']]) {
    const { r, gfx } = run([{ id: 'w', type: 'web', dur: 3, url: 'https://example.com/', find: 'x', ...extra }], false);
    assert.ok(!fs.existsSync(path.join(gfx, 'web')), 'no capture tried');
    assert.notEqual(r.status, 0, why);
    assert.match(r.stderr, /"w": safe_h = 300\.\.1700 px, only on a 9:16 full web card/, why);
  }
});

// a 9:16 web card opens on its first frame like a scene card (K105, frame sheet 2026-12-06_05-D14-card-switches-v2: the page
// background faded in over 0.35 s and the window popped in at 0.1 s while the face tile below it was there from frame 0 -> the
// camera's face showed through the card above the face tile, two faces for 4-5 frames)
test('a 9:16 web card is drawn on frame 0: no fade-in, no window pop, with or without "no_fade_in"', { skip: noChrome }, async () => {
  const { keyOf } = await import('../webshot_lib.mjs');
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'webopen-')); made.push(work);
  const sp = { id: 'w', type: 'web', canvas: 'v', layout: 'split', dur: 4, url: 'https://example.com/a', find: 'quote' };
  const dir = path.join(work, 'gfx', 'web'); fs.mkdirSync(dir, { recursive: true });
  const key = keyOf(path.join(work, 'gfx_specs.json'), sp);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=white:s=1290x2400', '-frames:v', '1', path.join(dir, `${key}.png`)]);
  fs.writeFileSync(path.join(dir, `${key}.json`), JSON.stringify({ kind: 'page', url: sp.url, final_url: sp.url, host: 'example.com', title: 'Example',
    width: 1290, height: 2400, phone: true, rects: [[200, 900, 800, 57]], text: [[900, 57]], captured: '2026-12-06T00:00:00.000Z' }));
  const { r, gfx } = render(work, [sp]);
  assert.equal(r.status, 0, r.stderr);
  const white = t => {
    const raw = execFileSync('ffmpeg', ['-v', 'error', '-ss', String(t), '-i', path.join(gfx, 'w.mov'), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], { maxBuffer: 64 * 1024 * 1024 });
    let n = 0; for (let i = 0; i < raw.length; i += 4) if (raw[i] > 240 && raw[i + 1] > 240 && raw[i + 2] > 240 && raw[i + 3] > 240) n++;
    return n;
  };
  const at0 = white(0), later = white(1.0);
  assert.ok(later > 200000, `the page window is drawn at 1.0 s (${later} white px)`);
  assert.ok(at0 > 0.9 * later, `frame 0 already shows the window: ${at0} white px vs ${later} at 1.0 s`);
});

// a 16:9 end card fades in like every other screen (switches.py SWITCH_S 0.35 s): the board of a long was there from one frame to
// the next (2026-12-16), only its words came in
test('a 16:9 end card fades in over ~0.35 s; a 9:16 one is still drawn on frame 0', { skip: noChrome }, () => {
  const { r, gfx } = run([{ ...card, id: 'wide' }, { ...card, id: 'tall', canvas: 'v' }], false);
  assert.equal(r.status, 0, r.stderr);
  const alpha = (mov, t, x, y, w) => {
    const raw = execFileSync('ffmpeg', ['-v', 'error', '-ss', String(t), '-i', mov, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
      { maxBuffer: 64 * 1024 * 1024 });
    return raw[(y * w + x) * 4 + 3];
  };
  const wide = path.join(gfx, 'wide.mov');
  assert.ok(alpha(wide, 0, 2400, 1300, 2560) < 60, `frame 0 of the 16:9 board is mostly see-through: ${alpha(wide, 0, 2400, 1300, 2560)}`);
  assert.ok(alpha(wide, 0.6, 2400, 1300, 2560) > 240, 'after the fade the 16:9 board is opaque');
  assert.ok(alpha(path.join(gfx, 'tall.mov'), 0, 540, 300, 1080) > 200, '9:16: the board is there on frame 0 (K105)');
});

// "foot": a small line under the pill ; without it the card as before
test('"foot" draws a small line under the pill; a card without it is unchanged', { skip: noChrome }, () => {
  const { r, gfx } = run([{ ...card, foot: 'co tydzień nowy film' }, { ...card, id: 'plain' }], false);
  assert.equal(r.status, 0, r.stderr);
  const frame = mov => execFileSync('ffmpeg', ['-v', 'error', '-ss', '1.6', '-i', mov, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], { maxBuffer: 64 * 1024 * 1024 });
  const a = frame(path.join(gfx, 'end.mov')), b = frame(path.join(gfx, 'plain.mov'));
  let diff = 0;
  for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 60) diff++;
  assert.ok(diff > 2000, `the foot line paints pixels, got ${diff}`);
});
