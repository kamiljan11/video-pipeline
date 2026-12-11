// What the recorder may open.
import path from 'node:path';
// script.json is written from news pages: the recorder opens only web pages, and local files only from the episode folder
export function webUrl(u) {
  const p = new URL(u);
  if (p.protocol !== 'https:' && p.protocol !== 'http:') throw new Error(`not a web page: ${u}`);
  return p.href;
}
export function episodeFile(f) {
  const abs = path.resolve(f);
  if (!abs.startsWith(process.cwd() + path.sep)) throw new Error(`file outside the episode folder: ${f}`);
  return 'file://' + abs;
}
