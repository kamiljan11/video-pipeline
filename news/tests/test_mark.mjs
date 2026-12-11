// node test_mark.mjs: markText marks a phrase in one text node and a phrase split across elements; a missing one = false
import fs from 'node:fs';
import { launch } from '../browser.mjs';
const src = fs.readFileSync(new URL('../record.mjs', import.meta.url), 'utf8');
const body = src.slice(src.indexOf('async function markText'), src.indexOf('async function findText'));
const markText = new Function(`return (${body.replace('async function markText', 'async function')})`)();
const page = await (await launch()).newPage();
await page.setContent('<p>Jedna fraza w jednym węźle.</p><ul><li><b>Everyday help:</b> <span>4 Hydrogen</span></li></ul><p>wybierz <a href="#">znany Ci</a> numer</p>');
const cases = [['fraza w jednym', true], ['Everyday help: 4 Hydrogen', true], ['wybierz znany Ci numer', true], ['nie ma tego', false]];
let bad = 0;
for (const [text, want] of cases) {
  const got = Boolean(await markText(page, text));
  if (got !== want) { bad++; console.error('FAIL', text, got); }
}
const marked = await page.evaluate(() => [...document.querySelectorAll('mark')].map(m => m.textContent).join('|'));
if (marked !== 'fraza w jednym|Everyday help:|4 Hydrogen|wybierz|znany Ci|numer') { bad++; console.error('FAIL marks', marked); }
console.log(bad ? `${bad} failed` : 'mark tests OK');
process.exit(bad ? 1 : 0);
