// Is this page a bot wall instead of the article? Shared by record.mjs and source_probe.mjs.
// Bot walls are short pages; an article that merely contains "security check" (e.g. "approve with a security
// check such as Face ID", 9to5mac 2026-11-13) is long, so the phrase only counts in the title or on a short page.
export const BLOCKED = /unable to access|Error 1020|you have been blocked|Access denied|Attention Required|człowiekiem|Just a moment|Verify you are human|Checking your browser|weryfikacji zabezpiecze|Performing security verification|security check|Undeclared Automated Tool/i;
export const WALL_MAX_CHARS = 2500;

export function looksBlocked(title, text) {
  return BLOCKED.test(title || '') || ((text || '').trim().length < WALL_MAX_CHARS && BLOCKED.test(text || ''));
}
