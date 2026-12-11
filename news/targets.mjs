// What the recorder may open.
// script.json is written from news pages: the recorder opens only public web pages, and local files only from the
// episode folder. The laptop runs local services (n8n, the secrets vault, dev servers): a loopback or LAN address
// must never reach a recording that is published. Names are checked by what they RESOLVE to, not by how they look
// ('localhost.', '127.0.0.1.nip.io' and friends). Left: DNS rebinding between this lookup and Chrome's own.
import dns from 'node:dns/promises';
import net from 'node:net';
import path from 'node:path';

const PRIVATE_V4 = [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16],
  ['172.16.0.0', 12], ['192.168.0.0', 16], ['224.0.0.0', 3]];

function v4(s) {
  const n = s.split('.').map(Number);
  return ((n[0] << 24) >>> 0) + (n[1] << 16) + (n[2] << 8) + n[3];
}

function v4Private(ip) {
  const x = v4(ip);
  return PRIVATE_V4.some(([base, bits]) => {
    const mask = (~0 << (32 - bits)) >>> 0;
    return ((x & mask) >>> 0) === ((v4(base) & mask) >>> 0);
  });
}

function v6Private(ip) {
  const h = ip.toLowerCase();
  const mapped = h.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/);
  if (mapped) return v4Private(mapped[1]);
  // ::/16 covers ::1, ::, IPv4-compatible ::a.b.c.d / ::7f00:1; fc00::/7 unique local; fe80::/10 link-local,
  // fec0::/10 site-local; ff00::/8 multicast
  return h.startsWith('::') || /^0*:/.test(h) || /^f[cd]/.test(h) || /^fe[89a-f]/.test(h) || h.startsWith('ff');
}

// true for an IP literal outside the public internet
export function privateIp(ip) {
  const kind = net.isIP(ip);
  if (kind === 4) return v4Private(ip);
  if (kind === 6) return v6Private(ip);
  return false;
}

function bareHost(hostname) {
  return hostname.toLowerCase().replace(/^\[|\]$/g, '').replace(/\.+$/, '');
}

// name-only check (no network): IP literals, localhost-like and single-label LAN names
export function privateHost(hostname) {
  const h = bareHost(hostname);
  if (net.isIP(h)) return privateIp(h);
  if (h === 'localhost' || h.endsWith('.localhost') || h.endsWith('.local') || h.endsWith('.internal')) return true;
  return !h.includes('.');  // single-label LAN name
}

// full check: the name, then every address it resolves to (an unresolvable name is refused too)
export async function publicHost(hostname) {
  if (privateHost(hostname)) return false;
  const h = bareHost(hostname);
  if (net.isIP(h)) return true;
  try {
    const addrs = await dns.lookup(h, { all: true });
    return addrs.length > 0 && !addrs.some(a => privateIp(a.address));
  } catch {
    return false;
  }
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

// every http(s) request of a browser context (navigation, redirects, subresources) must go to a host that resolves
// only to public addresses; a blocked one is logged as 'missing', which G2 stops on
export async function guardContext(ctx) {
  const seen = new Map();
  await ctx.route('**/*', async (route) => {
    const u = new URL(route.request().url());
    if (u.protocol === 'http:' || u.protocol === 'https:') {
      if (!seen.has(u.hostname)) seen.set(u.hostname, await publicHost(u.hostname));
      if (!seen.get(u.hostname)) {
        console.error('missing public host, blocked', u.hostname);
        return route.abort('blockedbyclient');
      }
    }
    return route.fallback();  // on to the ad filter registered before
  });
  // WebSockets do not pass through ctx.route: same rule, own handler
  await ctx.routeWebSocket(() => true, async (ws) => {
    const u = new URL(ws.url());
    if (!(await publicHost(u.hostname))) {
      console.error('missing public host, blocked websocket', u.hostname);
      return ws.close();
    }
    ws.connectToServer();
  });
}

// a segment id becomes file names (audio/<id>.wav, video/<id>.webm): a plain slug only
export function segmentId(id) {
  if (typeof id !== 'string' || !/^[a-z0-9][a-z0-9-]*$/.test(id)) throw new Error(`bad segment id '${id}': only a-z 0-9 -`);
  return id;
}
