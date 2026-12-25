// the limits of style/limits.json for the programs in gfx/. limits.py is their one reader: it knows your own file (VP_LIMITS) and stops
// on a typo. Asked once, when a limit is needed, not when a file is loaded
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

let known;
export function limits() {
  if (known) return known;
  const r = spawnSync('python3', [fileURLToPath(new URL('../limits.py', import.meta.url)), '--json'], { encoding: 'utf8', timeout: 60000 });
  if (r.status !== 0) throw new Error((r.stderr || r.error?.message || 'limits.py gave no answer').trim());
  return (known = JSON.parse(r.stdout));
}
