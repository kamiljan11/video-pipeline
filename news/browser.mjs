// One way to start Chrome for the news path (ADR-0050): playwright-core of this repo + the system Chrome, as gfx/ does.
// NEWS_CHROME overrides the binary. Never another project's node_modules.
import { chromium } from 'playwright-core';

export const CHROME = process.env.NEWS_CHROME || '/usr/bin/google-chrome';
export function launch(opts = {}) {
  return chromium.launch({ executablePath: CHROME, headless: true, ...opts });
}
