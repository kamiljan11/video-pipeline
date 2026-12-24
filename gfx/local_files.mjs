// the pictures, clips and style sheets on this disk that a card names, wherever in its spec: a value of its own ("img", "shots",
// "avatar"), or an address in typed svg, html or css. Their bytes are part of the card's key (render.mjs keyFor), so a picture replaced
// under its old name is drawn again (review 2026-12-24: a blurred screenshot never reached the film, the card kept the readable one).
// This looks for anything that could be an address and is a file; it does not follow the rules of html. What a browser really
// loads is compared with it while the card is drawn, and a file that is not in the list stops the render by name.
import { createHash } from 'crypto';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const KINDS = /\.(png|jpe?g|jfif|webp|gif|avif|bmp|ico|tiff?|svgz?|mp4|m4v|mov|webm|mkv|avi|css)$/i;
const CARRIES = /\.(svg|css)$/i;  // text that can name other files
const ENTITY = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", '#39': "'" };
const plain = s => s.replace(/&(amp|lt|gt|quot|apos|#39);/g, (_, e) => ENTITY[e]);

// the parts of a string that can be an address: all of it, what stands in quotes or in url(), and what stands between spaces,
// quotes, brackets, commas and equals signs
const parts = s => [s, ...[...s.matchAll(/"([^"]*)"|'([^']*)'|url\(\s*([^)]*?)\s*\)/gi)].map(m => m[1] ?? m[2] ?? m[3]), ...s.split(/[\s"'()<>,;=]+/)];

function paths(part, dirs) {
  const whole = plain(part.trim()), p = whole.replace(/[?#].*$/s, '');
  if (!p || whole.length > 4096 || !(KINDS.test(p) || KINDS.test(whole)) || /^(data|https?|blob|ph|tb):/i.test(p)) return [];
  if (/^file:\/\//i.test(p)) { try { return [fileURLToPath(p)]; } catch { return []; } }
  const bare = p.replace(/^file:/i, ''), names = [bare, whole];  // whole: a file named "logo #1.png", given as a path
  try { names.push(decodeURIComponent(bare)); } catch { /* a % that is only a % */ }
  return names.flatMap(n => (path.isAbsolute(n) ? [n] : dirs.map(d => path.resolve(d, n))));
}

// a text may end like a file name and be far too long for one: whatever the disk cannot look up is no file
const isFile = f => { try { return !!fs.statSync(f, { throwIfNoEntry: false })?.isFile(); } catch { return false; } };

// dirs = the folders a relative address may count from (the specs file's; gfx/, where the page is)
export function localFiles(spec, dirs) {
  const found = new Set();
  const look = (v, from, deep) => {
    if (typeof v === 'string') for (const p of new Set(parts(v))) for (const f of paths(p, from)) {
      if (found.has(f) || !isFile(f)) continue;
      found.add(f);
      if (CARRIES.test(f) && deep < 3) look(fs.readFileSync(f, 'utf8'), [path.dirname(f)], deep + 1);
    }
    else if (v && typeof v === 'object') for (const x of Object.values(v)) look(x, from, deep);
  };
  look(spec, dirs, 0);
  return [...found].sort();
}

const sums = new Map();  // read once while it stays the same file
function sum(f) {
  const st = fs.statSync(f), id = `${f}|${st.size}|${st.mtimeMs}`;
  if (!sums.has(id)) sums.set(id, createHash('sha1').update(fs.readFileSync(f)).digest('hex'));
  return sums.get(id);
}

// '' for a card that names no file, so its key stays as it was
export const filesKey = files => (files.length ? createHash('sha1').update(JSON.stringify(files.map(f => [path.basename(f), sum(f)]))).digest('hex').slice(0, 16) : '');
