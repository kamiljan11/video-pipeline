// "prop" pieces (drawing bake-off 2026-12-04, ADR-0036): a metaphor object drawn from a library or a picture, not a UI card.
// "src": "ph:<name>" = Phosphor duotone, "tb:<name>" = Tabler outline (node_modules, MIT), "file:<path>" = a PNG/SVG next to
// the specs (an AI prop, already cut out). resolveProps reads the file once and puts it in the piece as "svg" (inline markup,
// recoloured to the piece's tone through currentColor) or "img" (data: URL), so scene_lib stays free of file access.
import fs from 'node:fs';
import { PROP_CAN, propName } from './prop_acts.mjs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'node_modules');
const SETS = {
  ph: n => `${ROOT}/@phosphor-icons/core/assets/duotone/${n}-duotone.svg`,
  tb: n => `${ROOT}/@tabler/icons/icons/outline/${n}.svg`,
};
const NAME = /^[a-z0-9-]+$/;
const MIME = { '.png': 'image/png', '.svg': 'image/svg+xml', '.webp': 'image/webp' };

// one prop source -> { svg } or { img }; throws with the reason (a missing icon name must stop the render, not draw nothing)
export function propSource(src, baseDir, inline = false) {
  const m = /^(ph|tb|file):(.+)$/.exec(String(src ?? ''));
  if (!m) throw new Error(`prop "src" = ph:<phosphor name>, tb:<tabler name> or file:<path>, got ${JSON.stringify(src)}`);
  const [, set, name] = m;
  if (set === 'file') {
    const p = path.resolve(baseDir, name), ext = path.extname(p).toLowerCase();
    if (!MIME[ext] || !fs.existsSync(p)) throw new Error(`prop file ${JSON.stringify(name)} missing or not png/svg/webp`);
    // a prop that moves its own parts (PROP_CAN) is inline markup: CSS cannot reach inside an <img> (short "bramka" i6: the
    // barrier's arm never turned, NOTES_LOG 115); class "pri" keeps the picture's look
    if (inline && ext === '.svg') return { svg: fs.readFileSync(p, 'utf8').replace(/<svg /, '<svg class="pri" ').replace(/\s(width|height)="[^"]*"/g, '') };
    return { img: `data:${MIME[ext]};base64,${fs.readFileSync(p).toString('base64')}` };
  }
  if (!NAME.test(name)) throw new Error(`prop icon name ${JSON.stringify(name)}: a-z, 0-9, -`);
  const f = SETS[set](name);
  if (!fs.existsSync(f)) throw new Error(`prop ${set}:${name} is not in the ${set === 'ph' ? 'Phosphor' : 'Tabler'} set`);
  // the SVG keeps currentColor; the piece box sets color = its tone, so one palette colours every prop
  return { svg: fs.readFileSync(f, 'utf8').replace(/<svg /, '<svg class="prs" ').replace(/\s(width|height)="[^"]*"/g, '') };
}

const usesParts = e => !!PROP_CAN[propName(e.src)] && (e.acts ?? []).some(a => PROP_CAN[propName(e.src)].acts[a?.do]);

// every "prop" piece of every scene gets its svg/img; other specs come back unchanged
export function resolveProps(specs, baseDir) {
  return specs.map(sp => (sp.type !== 'scene' || !Array.isArray(sp.els) || !sp.els.some(e => e?.k === 'prop') ? sp
    : { ...sp, els: sp.els.map(e => (e?.k === 'prop' && e.src !== undefined ? { ...e, ...propSource(e.src, baseDir, usesParts(e)) } : e)) }));
}
