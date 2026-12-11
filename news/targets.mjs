// What the recorder may open.
// script.json is written from news pages: the recorder opens only public web pages, and local files only from the
// episode folder. The laptop runs local services (n8n, the secrets vault, dev servers): a loopback or LAN address
// must never reach a recording that is published.
import path from 'node:path';

const PRIVATE_V4 = [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16],
  ['172.16.0.0', 12], ['192.168.0.0', 16]];

function v4(s) {
  const n = s.split('.').map(Number);
  return ((n[0] << 24) >>> 0) + (n[1] << 16) + (n[2] << 8) + n[3];
}

function v4Private(h) {
  if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(h)) return false;
  const ip = v4(h);
  return PRIVATE_V4.some(([base, bits]) => {
    const mask = (~0 << (32 - bits)) >>> 0;
    return ((ip & mask) >>> 0) === ((v4(base) & mask) >>> 0);
  });
}

// true for a host that is not on the public internet (name-based: a public name that resolves to a private address
// is not caught here; the frame review in watch.py is the second line)
export function privateHost(hostname) {
  const h = hostname.toLowerCase().replace(/^\[|\]$/g, '');
  if (h === 'localhost' || h.endsWith('.localhost') || h.endsWith('.local') || h.endsWith('.internal')) return true;
  if (h.includes(':')) return h === '::1' || h === '::' || /^f[cd]/.test(h) || h.startsWith('fe80') || h.startsWith('::ffff:');
  if (!h.includes('.')) return true;  // single-label LAN name
  return v4Private(h);
}

export function webUrl(u) {
  const p = new URL(u);
  if (p.protocol !== 'https:' && p.protocol !== 'http:') throw new Error(`not a web page: ${u}`);
  if (privateHost(p.hostname)) throw new Error(`not a public web page: ${u}`);
  return p.href;
}

export function episodeFile(f) {
  const abs = path.resolve(f);
  if (!abs.startsWith(process.cwd() + path.sep)) throw new Error(`file outside the episode folder: ${f}`);
  return 'file://' + abs;
}

// every http(s) request of a browser context (redirects and page subresources too) must go to a public host;
// a blocked one is logged as 'missing', which G2 stops on
export async function guardContext(ctx) {
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if ((u.protocol === 'http:' || u.protocol === 'https:') && privateHost(u.hostname)) {
      console.error('missing public host, blocked', u.hostname);
      return route.abort('blockedbyclient');
    }
    return route.fallback();  // on to the ad filter registered before
  });
}
