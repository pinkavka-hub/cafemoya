// API pro statistiky: /api/m (měření), /api/prihlaseni, /api/odhlaseni, /api/statistiky. Všechno ostatní jsou statické soubory.
const RELACE = '__Host-cl-admin', RELACE_S = 30 * 86400, DNY = [7, 30, 365, 0];
const enc = new TextEncoder();
const denCR = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Prague' });
const json = (data, status = 200, h = {}) => Response.json(data, { status, headers: { 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', ...h } });
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const sha = t => crypto.subtle.digest('SHA-256', enc.encode(t));

async function stejne(a, b) { // porovnání, které neprozradí, kolik znaků sedí
  const [x, y] = await Promise.all([sha(a), sha(b)]);
  return crypto.subtle.timingSafeEqual(x, y);
}
const klic = heslo => sha('cvicne-listy-relace|' + heslo).then(k => crypto.subtle.importKey('raw', k, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign', 'verify']));
async function novaRelace(heslo) {
  const do_ = String(Math.floor(Date.now() / 1000) + RELACE_S);
  return do_ + '.' + hex(await crypto.subtle.sign('HMAC', await klic(heslo), enc.encode(do_)));
}
async function platnaRelace(request, heslo) {
  const c = (request.headers.get('Cookie') || '').split(/;\s*/).find(x => x.startsWith(RELACE + '='));
  const m = c && /^(\d{10})\.([0-9a-f]{64})$/.exec(c.slice(RELACE.length + 1));
  if (!m || +m[1] < Date.now() / 1000) return false;
  return crypto.subtle.verify('HMAC', await klic(heslo), Uint8Array.from(m[2].match(/../g), x => parseInt(x, 16)), enc.encode(m[1]));
}

async function otisk(env, request, den) { // vrací 1, když tenhle návštěvník dnes ještě nebyl
  const nova = hex(crypto.getRandomValues(new Uint8Array(16)));
  const [vlozeno, cteni] = await env.DB.batch([
    env.DB.prepare('INSERT OR IGNORE INTO sul (den, hodnota) VALUES (?, ?)').bind(den, nova),
    env.DB.prepare('SELECT hodnota FROM sul WHERE den = ?').bind(den),
  ]);
  if (vlozeno.meta.changes) await env.DB.batch([env.DB.prepare('DELETE FROM sul WHERE den < ?').bind(den), env.DB.prepare('DELETE FROM otisky WHERE den < ?').bind(den)]);
  const o = hex(await sha([cteni.results[0].hodnota, request.headers.get('CF-Connecting-IP') || '', request.headers.get('User-Agent') || ''].join('|')));
  return (await env.DB.prepare('INSERT OR IGNORE INTO otisky (den, otisk) VALUES (?, ?)').bind(den, o).run()).meta.changes ? 1 : 0;
}

async function zmer(env, request, d) {
  const slovo = x => typeof x === 'string' && /^[a-z]{1,24}$/i.test(x) ? x : null, cislo = (x, a, b) => Number.isInteger(x) && x >= a && x <= b ? x : null;
  const typ = ['navsteva', 'predmet', 'stazeni'].includes(d?.typ) ? d.typ : null, predmet = slovo(d?.predmet);
  if (!typ || typ !== 'navsteva' && !predmet) return;
  const ua = request.headers.get('User-Agent') || '', den = denCR.format(new Date());
  const jazyk = /^([a-z]{2,3})(-|$)/i.exec(typeof d.jazyk === 'string' ? d.jazyk : '')?.[1].toLowerCase() || null;
  const zarizeni = /iPad|Tablet|Android(?!.*Mobile)/i.test(ua) || d.dotyk === true && /Macintosh/.test(ua) ? 'tablet' : /Mobi|iPhone/i.test(ua) ? 'mobil' : 'pocitac';
  const novy = typ === 'navsteva' ? await otisk(env, request, den) : 0;
  await env.DB.prepare('INSERT INTO udalosti (cas, den, typ, novy, predmet, tema, trida, stran, jazyk, zeme, zarizeni) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
    .bind(Date.now(), den, typ, novy, typ === 'navsteva' ? null : predmet, typ === 'stazeni' ? slovo(d.tema) : null, cislo(d.trida, 1, 9), typ === 'stazeni' ? cislo(d.stran, 1, 60) : null, jazyk, slovo(request.cf?.country), zarizeni).run();
}

async function statistiky(env, dni) {
  const dnes = denCR.format(new Date()), od = dni ? new Date(Date.parse(dnes) - (dni - 1) * 864e5).toISOString().slice(0, 10) : '0000-00-00';
  const P = "SUM(novy) AS lide, SUM(typ = 'stazeni') AS stazeni", q = (s, ...a) => env.DB.prepare(s).bind(...a), podle = s => q(`SELECT ${s} AS k, ${P} FROM udalosti WHERE den >= ? GROUP BY 1 HAVING lide > 0 OR stazeni > 0 ORDER BY stazeni DESC, lide DESC LIMIT 40`, od);
  const r = await env.DB.batch([
    q(`SELECT ${P}, SUM(typ = 'navsteva') AS otevreni, SUM(stran) AS stran FROM udalosti WHERE den >= ?`, od),
    q(`SELECT ${P} FROM udalosti WHERE den = ?`, dnes),
    q('SELECT MIN(den) AS den FROM udalosti'),
    q(`SELECT den, ${P} FROM udalosti WHERE den >= ? GROUP BY den ORDER BY den`, od),
    q("SELECT predmet AS k, SUM(typ = 'predmet') AS otevreni, SUM(typ = 'stazeni') AS stazeni FROM udalosti WHERE den >= ? AND predmet IS NOT NULL GROUP BY 1 ORDER BY stazeni DESC, otevreni DESC LIMIT 40", od),
    q("SELECT predmet, tema, COUNT(*) AS stazeni FROM udalosti WHERE den >= ? AND typ = 'stazeni' GROUP BY 1, 2 ORDER BY stazeni DESC LIMIT 12", od),
    q("SELECT trida AS k, COUNT(*) AS stazeni FROM udalosti WHERE den >= ? AND typ = 'stazeni' GROUP BY 1 ORDER BY 1", od),
    podle('jazyk'), podle('zeme'), podle('zarizeni'),
  ]);
  const [souhrn, dnesek, zac, dny, predmety, ukoly, tridy, jazyky, zeme, zarizeni] = r.map(x => x.results);
  return { dnes, od: dni ? od : null, zacatek: zac[0].den, souhrn: souhrn[0], dnesek: dnesek[0], dny, predmety, ukoly, tridy, jazyky, zeme, zarizeni };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url), cesta = request.method + ' ' + url.pathname, ip = request.headers.get('CF-Connecting-IP') || '-';
    if (request.method === 'POST') { // jen z vlastních stránek a jen krátké zprávy
      if (request.headers.get('Origin') !== url.origin) return json({ chyba: 'puvod' }, 403);
      if (+(request.headers.get('Content-Length') || 0) > 2000) return json({ chyba: 'velikost' }, 413);
    }
    if (cesta === 'POST /api/m') {
      if (/bot|crawl|spider|headless|lighthouse|preview/i.test(request.headers.get('User-Agent') || 'bot')) return new Response(null, { status: 204 });
      if (!(await env.LIMIT_MERENI.limit({ key: ip })).success) return new Response(null, { status: 429 });
      const d = await request.json().catch(() => null);
      ctx.waitUntil(zmer(env, request, d).catch(e => console.error('mereni', e)));
      return new Response(null, { status: 204 });
    }
    if (!url.pathname.startsWith('/api/')) return new Response('Stránka neexistuje.', { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    const heslo = env.ADMIN_HESLO;
    if (!heslo) return json({ chyba: 'bez_hesla' }, 503);
    if (cesta === 'POST /api/prihlaseni') {
      if (!(await env.LIMIT_HESLO.limit({ key: ip })).success) return json({ chyba: 'moc_pokusu' }, 429);
      const d = await request.json().catch(() => null);
      if (typeof d?.heslo !== 'string' || !await stejne(d.heslo, heslo)) return json({ chyba: 'heslo' }, 401);
      return json({ ok: true }, 200, { 'Set-Cookie': `${RELACE}=${await novaRelace(heslo)}; Path=/; Max-Age=${RELACE_S}; HttpOnly; Secure; SameSite=Strict` });
    }
    if (cesta === 'POST /api/odhlaseni') return json({ ok: true }, 200, { 'Set-Cookie': `${RELACE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict` });
    if (cesta === 'GET /api/statistiky') {
      if (!await platnaRelace(request, heslo)) return json({ chyba: 'prihlaseni' }, 401);
      const dni = +url.searchParams.get('dni');
      return json(await statistiky(env, DNY.includes(dni) ? dni : 30));
    }
    return json({ chyba: 'neznama_adresa' }, 404);
  },
};
