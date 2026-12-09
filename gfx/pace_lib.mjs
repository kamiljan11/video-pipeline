// How many browser pages render cards at once, and a screenshot that waits out a busy machine (night 2026-11-09/10:
// 6 pages under load ~40 from another job hit page.screenshot's 30 s timeout on every try; each card alone rendered fine).
// Not in any card's key: changing this file renders nothing again (stills stay accepted).
export const PAGES_MAX = 6;
export const PAGES_CAP = 16;  // GFX_PAGES above this is refused: every page is a 2560x1440 chromium tab (memory)
export const SHOT_TIMEOUTS = [30000, 90000, 240000];  // ms per try: a busy machine gets longer waits, not the same one again

// pages = free cores / 4 (one page = chromium compositor + ffmpeg later), 1..PAGES_MAX; GFX_PAGES=<n> overrides
export function pageCount(cpus, load1, env = '') {
  if (env !== '' && env !== undefined) {
    const n = Number(env);
    if (!Number.isInteger(n) || n < 1 || n > PAGES_CAP) throw new Error(`GFX_PAGES=${env}: want a whole number 1-${PAGES_CAP}`);
    return n;
  }
  return Math.max(1, Math.min(PAGES_MAX, Math.floor((cpus - load1) / 4)));
}

// browsers for the pages: one per two pages (each browser has one GPU/compositor process all its pages wait on); stills
// are quick and stay in one
export const browsersFor = (pages, stills = false) => (stills ? 1 : Math.max(1, Math.ceil(pages / 2)));

const isTimeout = e => e?.name === 'TimeoutError' || /Timeout \d+ms exceeded/.test(String(e?.message));

// page.screenshot with longer waits on a timeout; any other error, or the last timeout, is thrown with the card id
export async function shot(page, opts, id, log = console.error, waits = SHOT_TIMEOUTS) {
  for (let i = 0; i < waits.length; i++) {
    try { return await page.screenshot({ ...opts, timeout: waits[i] }); }
    catch (e) {
      if (!isTimeout(e) || i === waits.length - 1) throw new Error(`${id}: screenshot ${e.message}`);
      log(`slow gfx ${id}: screenshot over ${waits[i] / 1000} s (machine busy), waiting ${waits[i + 1] / 1000} s`);
    }
  }
}

// Disk (2026-12-06: the dry long's cards filled ~/Dane, 19 GB for 44 of 139 cards). Measured on that long: a full card
// is ProRes 4444 at the frame size, 35 MB per card-second on average, 57 at the worst; a draft card (GFX_DRAFT=1:
// run_v4.sh DRY=1, the 640x360 dry film) is half the frame and qscale 12, 3.6 MB/s. MB_PER_S are those worst cases with
// a margin. A behind card counts twice (behind.py keeps the drawn card as <id>.front.mov next to the cut-out one); the
// PNG frames of the cards being drawn (one folder per page, deleted after each encode) sit inside DISK_KEEP_GB.
export const MB_PER_S = { full: 60, draft: 6 };
export const DISK_KEEP_GB = 15;  // the render refuses when it would leave less than this free
export const DRAFT_TAG = '|draft720';  // in a draft card's .mov key: the full render does not take a draft card as done

// the ffmpeg codec args of a card's .mov; a draft is scaled to half the frame (a card that is cut out behind the speaker
// keeps the frame size: behind.py checks it) and coarser quantised
// D 2026-12-09 (ADR-0045): a full card at qscale 4, not ProRes's default: on a busy 2K card 625 -> 276 MB, decoded in
// 8.5 s instead of 14 s, the final film (x264 crf 18) 50.6 vs 50.9 dB PSNR against the lossless composite
export const CARD_QSCALE = 4;
export function movArgs(draft, behind) {
  const base = ['-threads', '8', '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le'];
  return draft && !behind ? ['-vf', 'scale=iw/2:ih/2:flags=bicubic', ...base, '-qscale:v', '12'] : [...base, '-qscale:v', String(CARD_QSCALE)];
}

// GB the cards still to render will take, and whether that leaves DISK_KEEP_GB free: {need, free, ok}. Nothing to draw
// is always ok: a render with every card done writes nothing (the review of cdd1394: it stopped run_v4.sh at gfx)
export function diskCheck(seconds, draft, freeBytes, keepGb = DISK_KEEP_GB) {
  const need = seconds * (draft ? MB_PER_S.draft : MB_PER_S.full) / 1024, free = freeBytes / 1024 ** 3;
  return { need: Math.round(need * 10) / 10, free: Math.round(free * 10) / 10, ok: seconds <= 0 || free - need >= keepGb };
}

// ms behind.py may take for the "behind" cards: 2.5 s per frame (2026-12-08 long: 1878 frames in 2386 s = 1.27 s/frame,
// over the old fixed 1800 s), never under 30 min; BEHIND_TIMEOUT_S overrides
export function behindTimeoutMs(specs, env = {}, fps = 30) {
  if (env.BEHIND_TIMEOUT_S && Number(env.BEHIND_TIMEOUT_S) > 0) return Number(env.BEHIND_TIMEOUT_S) * 1000;
  const frames = specs.filter(sp => sp.behind).reduce((a, sp) => a + (sp.dur || 0) * fps, 0);
  return Math.max(1800, Math.ceil(frames * 2.5)) * 1000;
}

// the first of the candidate disks ({dir, freeBytes}) where the cards fit with DISK_KEEP_GB left, or null: named in the
// refusal so the gfx folder can be moved there (2026-12-08 00:41: the gate stopped on ~/Dane while / had room)
export function diskWithRoom(seconds, draft, candidates, keepGb = DISK_KEEP_GB) {
  return candidates.find(c => diskCheck(seconds, draft, c.freeBytes, keepGb).ok) ?? null;
}

// seconds of card a list of specs will write: a behind card twice (its front copy stays)
export const cardSeconds = specs => specs.reduce((a, sp) => a + (sp.dur || 0) * (sp.behind ? 2 : 1), 0);

// the key written next to a card's .mov: a draft carries DRAFT_TAG (a behind card is never a draft: behind.py needs the
// frame size), so the full render does not take a draft as done
export const movKey = (key, draft, behind) => (draft && !behind ? `${key ?? ''}${DRAFT_TAG}` : key);

// is a card's .mov done? have = its .key file (null: none), key = the card's key now (null/'' for a card without one).
// A draft run also takes a full card as done (it is better than a draft); a full run takes only a full card
export function freshCard(have, key, draft, behind) {
  if (key) return have === movKey(key, draft, behind) || (draft && have === key);
  return have === null || (draft && !behind && have === DRAFT_TAG);
}
