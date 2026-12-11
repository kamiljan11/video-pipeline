// Record the animated intro (intro.html) to intro/intro.mp4: 1920x1080, 30 fps, 8.2 s, silent stereo track.
// usage: node <repo>/news/intro/intro.mjs   (run from the episode folder: reads and writes its intro/)
import { launch } from '../browser.mjs';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';

const dir = `${process.cwd()}/intro/`;  // the episode's intro (ADR-0050), not the template in the repo
const tmp = `${dir}rec`;
fs.mkdirSync(tmp, { recursive: true });
const browser = await launch();
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: tmp, size: { width: 1920, height: 1080 } } });
const page = await ctx.newPage();
const t0 = Date.now();
await page.goto(`file://${dir}intro.html`, { waitUntil: 'load' });
const lead = (Date.now() - t0) / 1000;          // time before the page started animating
await page.waitForTimeout(8400);
const video = page.video();
await ctx.close();
await browser.close();
const webm = await video.path();
execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', String(lead), '-i', webm, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
  '-t', '8.2', '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-c:a', 'aac', '-ar', '48000', '-shortest',
  `${dir}intro.mp4`]);
fs.unlinkSync(webm);
console.log('intro ->', `${dir}intro.mp4`, 'lead', lead.toFixed(2));
