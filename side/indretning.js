// Delte indretninger som tekst. Den, der tegner, sender teksten som en sag på GitHub, og når den er godkendt, lægger data/indretninger.mjs den i side/<by>-indretninger.json.
// Steder er hele centimeter mod øst og nord fra et punkt i huset. Teksten kommer udefra, så alt, der ikke passer præcist, bliver afvist.
export const MAX = 300, pænt = (t, n) => String(t ?? '').normalize('NFC').replace(/[^\p{L}\p{N} ,.\-&/()+']/gu, '').replace(/\s+/g, ' ').trim().slice(0, n).trim();

// d: {by, hus: [bredde, længde], navn, ting: [['væg', x, y, x, y], ['dør', x, y, x, y, vend], ['vindue', x, y, x, y], ['rum', x, y, navn]]}
export const skriv = d => ['indretning 1', 'by ' + d.by, 'hus ' + d.hus.map(v => v.toFixed(7)).join(' '), 'navn ' + pænt(d.navn, 40), ...d.ting.map(t => t.join(' ')), 'slut'].join('\n');

export function læs(tekst) {
  const l = String(tekst ?? '').slice(0, 60000).split(/\r?\n/).map(s => s.trim()), a = l.indexOf('indretning 1'), b = l.indexOf('slut', a), fejl = t => { throw new Error(t); }; if (a < 0 || b < 0) fejl('Der er ingen indretning i teksten');
  const r = l.slice(a + 1, b).filter(Boolean), by = /^by ([a-z0-9-]{1,40})$/.exec(r[0])?.[1], hus = /^hus (-?\d{1,2}\.\d{1,9}) (-?\d{1,3}\.\d{1,9})$/.exec(r[1])?.slice(1).map(Number), navn = /^navn (.+)$/.exec(r[2])?.[1]; if (!by || !hus || !navn || !pænt(navn, 40)) fejl('By, hus eller navn mangler');
  const ting = r.slice(3).map(s => { let m = /^(væg|dør|vindue) (-?\d{1,5}) (-?\d{1,5}) (-?\d{1,5}) (-?\d{1,5})(?: ([0-3]))?$/.exec(s); if (m) { const k = m.slice(2, 6).map(Number), L = Math.hypot(k[2] - k[0], k[3] - k[1]); if (L < 15 || L > 20000) fejl('En væg, dør eller et vindue har en forkert længde: ' + s.slice(0, 60)); return [m[1], ...k, ...(m[1] === 'dør' && +m[6] ? [+m[6]] : [])]; } m = /^rum (-?\d{1,5}) (-?\d{1,5}) (.+)$/.exec(s); const n = m && pænt(m[3], 30); return n ? ['rum', +m[1], +m[2], n] : fejl('Linjen kan ikke læses: ' + s.slice(0, 60)); });
  if (!ting.length || ting.length > MAX) fejl(`Der skal være mellem 1 og ${MAX} ting i tegningen`); return {by, hus, navn: pænt(navn, 40), ting};
}

// Listen i side/<by>-indretninger.json. id er sagens nummer, så en rettet sag erstatter den gamle.
export const sætInd = (liste, d, id, dato) => [...liste.filter(q => q.id !== id), {id, dato, navn: d.navn, hus: d.hus, ting: d.ting}].sort((a, b) => a.id - b.id);
export const somFil = liste => '{"liste":[' + liste.map(q => '\n' + JSON.stringify(q)).join(',') + (liste.length ? '\n' : '') + ']}\n';
