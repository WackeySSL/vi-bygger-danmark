// Regning på huse: ydermure, mål, grunden om huset, snit og koordinater. Ingen skærm og intet kort, så det kan prøves for sig selv (proever/husmaal.mjs).
// Et hus er en liste af dele. Hver del er hjørnerne i en mangekant, [øst, nord] i meter.
export const afst = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
export const fortegn = p => p.reduce((s, q, i) => { const n = p[(i + 1) % p.length]; return s + (q[0] - p[0][0]) * (n[1] - p[0][1]) - (n[0] - p[0][0]) * (q[1] - p[0][1]); }, 0) / 2; // arealet, positivt når hjørnerne går mod uret
export const inde = (p, x, y) => { let i = false; for (let a = 0, b = p.length - 1; a < p.length; b = a++) { const [c, d] = p[a], [e, f] = p[b]; if (d > y !== f > y && x < (e - c) * (y - d) / (f - d) + c) i = !i; } return i; };
export const påLinje = (q, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return [a[0] + t * dx, a[1] + t * dy]; };
export const tilKant = (p, q) => p.reduce((m, a, i) => Math.min(m, afst(q, påLinje(q, a, p[(i + 1) % p.length]))), 1e9); // afstand fra et punkt til kanten
export const rører = (p, q, d = .3) => p.some(v => inde(q, ...v) || tilKant(q, v) < d) || q.some(v => inde(p, ...v) || tilKant(p, v) < d);

// Ydermurene: kanter, der ligger op ad eller inde i en anden del af huset, tages ud, og stykker i forlængelse af hinanden samles til én væg.
export function ydermure(dele) {
  let ud = [];
  dele.forEach((p0, nr) => { const p = fortegn(p0) < 0 ? [...p0].reverse() : p0, andre = dele.filter((_, i) => i !== nr);
    p.forEach((a, i) => { const b = p[(i + 1) % p.length], L = afst(a, b); if (L < .05) return; const ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, n = [uy, -ux], t = [0, L]; // n peger ud af huset
      for (const q of andre) q.forEach((c, j) => { const e = q[(j + 1) % q.length], sc = (c[0] - a[0]) * n[0] + (c[1] - a[1]) * n[1], se = (e[0] - a[0]) * n[0] + (e[1] - a[1]) * n[1], lc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy, le = (e[0] - a[0]) * ux + (e[1] - a[1]) * uy; if (Math.abs(sc) < .35) t.push(lc); if (sc * se < 0) t.push(lc + (le - lc) * sc / (sc - se)); });
      const s = t.filter(v => v >= 0 && v <= L).sort((v, w) => v - w); for (let k = 1; k < s.length; k++) { const l = s[k] - s[k - 1]; if (l < .02) continue; const m = (s[k] + s[k - 1]) / 2, fri = d => !andre.some(q => inde(q, a[0] + ux * m + n[0] * d, a[1] + uy * m + n[1] * d)); if (fri(.1) && fri(.3)) ud.push({a: [a[0] + ux * s[k - 1], a[1] + uy * s[k - 1]], b: [a[0] + ux * s[k], a[1] + uy * s[k]], n}); } }); });
  for (let igen = true; igen;) { igen = false; ydre: for (const v of ud) for (const w of ud) { if (v === w || v.n[0] * w.n[0] + v.n[1] * w.n[1] < .9995 || afst(v.b, w.a) > .35 || Math.abs((w.b[0] - v.a[0]) * v.n[0] + (w.b[1] - v.a[1]) * v.n[1]) > .15) continue; v.b = w.b; ud = ud.filter(q => q !== w); igen = true; break ydre; } }
  return ud.map(v => ({...v, L: afst(v.a, v.b)})).filter(v => v.L > .15);
}

// Arealet under hele huset. Delene kan overlappe, så der måles i vandrette strimler, hvor hvert sted kun tæller én gang.
export function fodaftryk(dele) {
  const kanter = dele.flatMap(p => p.map((a, i) => [a, p[(i + 1) % p.length]])), y = kanter.map(k => k[0][1]), xVed = ([a, b], h) => a[0] + (b[0] - a[0]) * (h - a[1]) / (b[1] - a[1]);
  kanter.forEach(([a, b], i) => { for (let j = 0; j < i; j++) { const [c, d] = kanter[j], n = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0]); if (Math.abs(n) < 1e-9) continue; const t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / n, u = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / n; if (t > 0 && t < 1 && u > 0 && u < 1) y.push(a[1] + t * (b[1] - a[1])); } });
  y.sort((a, b) => a - b); let sum = 0; for (let i = 1; i < y.length; i++) { const h = y[i] - y[i - 1]; if (h < 1e-6) continue; const m = (y[i] + y[i - 1]) / 2, l = []; for (const p of dele) { const x = []; p.forEach((a, j) => { const b = p[(j + 1) % p.length]; if (a[1] > m !== b[1] > m) x.push(xVed([a, b], m)); }); x.sort((a, b) => a - b); for (let j = 1; j < x.length; j += 2) l.push([x[j - 1], x[j]]); } l.sort((a, b) => a[0] - b[0]); let til = -1e9; for (const [a, b] of l) { if (b > til) { sum += h * (b - Math.max(a, til)); til = b; } } }
  return sum;
}

// Længde og bredde målt langs den længste væg
export function udstrækning(punkter, mure) {
  const v = mure.reduce((a, b) => b.L > a.L ? b : a), u = [(v.b[0] - v.a[0]) / v.L, (v.b[1] - v.a[1]) / v.L], s = punkter.map(q => q[0] * u[0] + q[1] * u[1]), t = punkter.map(q => -q[0] * u[1] + q[1] * u[0]), s0 = Math.min(...s), s1 = Math.max(...s), t0 = Math.min(...t), t1 = Math.max(...t), c = [(s0 + s1) / 2, (t0 + t1) / 2];
  return {u, l: s1 - s0, b: t1 - t0, c: [c[0] * u[0] - c[1] * u[1], c[0] * u[1] + c[1] * u[0]]};
}

// Grunden om et punkt. Skellene er løse streger [[a, b], ...]; her følges de rundt, til ringen om punktet er lukket.
export function grund(streger, x, y) {
  const K = new Map(), nø = q => Math.round(q[0] * 50) + ',' + Math.round(q[1] * 50), til = (a, b) => { const k = nø(a), l = K.get(k); if (!l) K.set(k, {q: a, ud: [b]}); else if (!l.ud.some(c => nø(c) === nø(b))) l.ud.push(b); };
  for (const [a, b] of streger) if (nø(a) !== nø(b)) { til(a, b); til(b, a); }
  const kryds = []; for (const [a, b] of streger) if (a[1] > y !== b[1] > y) { const X = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); if (X > x) kryds.push({X, a, b}); } kryds.sort((p, q) => p.X - q.X);
  for (const {a, b} of kryds) { let [f, t] = a[1] < b[1] ? [a, b] : [b, a]; const s0 = nø(f) + '>' + nø(t), ring = []; let lukket = false; // mod nord, så punktet ligger til venstre
    for (let i = 0; i < 6000; i++) { ring.push(f); const k = K.get(nø(t)), r = Math.atan2(f[1] - t[1], f[0] - t[0]); let n = null, bd = 9; for (const q of k.ud) { const d = nø(q) === nø(f) ? 6.2831853 : ((r - Math.atan2(q[1] - t[1], q[0] - t[0])) % 6.2831853 + 6.2831853) % 6.2831853; if (d < bd) { bd = d; n = q; } } f = t; t = n; if (nø(f) + '>' + nø(t) === s0) { lukket = true; break; } }
    if (lukket && fortegn(ring) > 1 && inde(ring, x, y)) return ring; } // en ring med uret er en ø inde i grunden: prøv den næste streg
  return null;
}

// Streger i et skel, der går ud og samme vej tilbage, tages væk
const udenBlinde = r => { const l = r.filter((q, i) => afst(q, r[(i + 1) % r.length]) > .005); for (let i = 0; i < l.length && l.length > 3;) { const n = l.length; if (afst(l[i], l[(i + 2) % n]) < .03) { const a = (i + 1) % n, b = (i + 2) % n; l.splice(Math.max(a, b), 1); l.splice(Math.min(a, b), 1); i = Math.max(0, i - 3); } else i++; } return l; };
// Den del af et hus, der ligger på grunden. Giver en liste, for et skel kan dele huset i flere stykker.
export function påGrund(p, ring) {
  const mod = q => fortegn(q) < 0 ? [...q].reverse() : [...q], A = mod(p).filter((q, i, l) => afst(q, l[(i + 1) % l.length]) > .001), R = mod(udenBlinde(ring)).map(([x, y], i) => [x + 1.3e-4 * Math.sin(i * 7.1 + 1), y + 1.3e-4 * Math.cos(i * 3.7 + 2)]), a = A.map(q => [[0, q]]), b = R.map(q => [[0, q]]); // skellet rykkes en brøkdel af en millimeter, så to streger aldrig ligger præcis oven i hinanden
  A.forEach((q, i) => { const w = A[(i + 1) % A.length]; R.forEach((c, j) => { const d = R[(j + 1) % R.length], n = (w[0] - q[0]) * (d[1] - c[1]) - (w[1] - q[1]) * (d[0] - c[0]); if (Math.abs(n) < 1e-12) return; const t = ((c[0] - q[0]) * (d[1] - c[1]) - (c[1] - q[1]) * (d[0] - c[0])) / n, u = ((c[0] - q[0]) * (w[1] - q[1]) - (c[1] - q[1]) * (w[0] - q[0])) / n; if (t > 0 && t < 1 && u > 0 && u < 1) { const x = [q[0] + t * (w[0] - q[0]), q[1] + t * (w[1] - q[1])]; a[i].push([t, x]); b[j].push([u, x]); } }); });
  const næste = new Map(), læg = (P, k, Q) => { const l = k.flatMap(s => s.sort((v, w) => v[0] - w[0]).map(v => v[1])); l.forEach((q, i) => { const w = l[(i + 1) % l.length]; if (inde(Q, (q[0] + w[0]) / 2, (q[1] + w[1]) / 2)) næste.set(q, w); }); }; læg(A, a, R); læg(R, b, A);
  const ud = []; while (næste.size) { const s = næste.keys().next().value, r = []; let q = s; while (næste.has(q)) { r.push(q); const w = næste.get(q); næste.delete(q); q = w; } if (q === s && r.length > 2 && fortegn(r) > .05) ud.push(r); } return ud;
}
// Deler trekanter dér, hvor de krydser skellet. Giver det, der ligger på grunden, og det, der ligger udenfor.
export function delVedSkel(lister, ringe) {
  const navne = Object.keys(lister), tom = () => Object.fromEntries(navne.map(k => [k, []])), ind = tom(), ud = tom(), R = ringe.map(udenBlinde), kanter = R.flatMap(r => r.map((a, i) => [a, r[(i + 1) % r.length]])), n = lister.position[0].length / 9;
  for (let i = 0; i < n; i++) { let stk = [Object.fromEntries(navne.map(k => { const [v, m] = lister[k]; return [k, [Array.from(v.slice(3 * i * m, 3 * (i + 1) * m)), m]]; }))]; const P = stk[0].position[0], x0 = Math.min(P[0], P[3], P[6]), x1 = Math.max(P[0], P[3], P[6]), y0 = -Math.max(P[2], P[5], P[8]), y1 = -Math.min(P[2], P[5], P[8]);
    for (const [a, b] of kanter) { if (Math.max(a[0], b[0]) < x0 || Math.min(a[0], b[0]) > x1 || Math.max(a[1], b[1]) < y0 || Math.min(a[1], b[1]) > y1) continue; const L = afst(a, b), e = [(b[1] - a[1]) / L, -(b[0] - a[0]) / L], d = a[0] * e[0] + a[1] * e[1]; stk = stk.flatMap(q => [skær(q, e[0], e[1], d), skær(q, -e[0], -e[1], -d)].filter(r => r.position.length).map(r => Object.fromEntries(navne.map(k => [k, [r[k], q[k][1]]])))); }
    for (const q of stk) { const p = q.position[0]; for (let t = 0; t < p.length / 9; t++) { const x = (p[9 * t] + p[9 * t + 3] + p[9 * t + 6]) / 3, y = -(p[9 * t + 2] + p[9 * t + 5] + p[9 * t + 8]) / 3, til = R.some(r => inde(r, x, y)) ? ind : ud; for (const k of navne) { const m = 3 * q[k][1]; for (let c = t * m; c < (t + 1) * m; c++) til[k].push(q[k][0][c]); } } } }
  return {ind, ud};
}

// Skærer trekanter med en lodret flade. nx, ny er retningen, der bliver stående, og d er fladens sted: øst*nx + nord*ny >= d beholdes.
// lister: {navn: [tal, antal pr. hjørne]} med position som [øst, højde, -nord]. Giver de samme lister efter snittet og snittets streger.
export function skær(lister, nx, ny, d, nz = 0) { // med nz kan fladen også ligge ned
  const P = lister.position[0], navne = Object.keys(lister), ud = Object.fromEntries(navne.map(k => [k, []])), streger = [], hj = (i, j, t) => { for (const k of navne) { const [v, n] = lister[k]; for (let c = 0; c < n; c++) ud[k].push(j < 0 ? v[i * n + c] : v[i * n + c] + (v[j * n + c] - v[i * n + c]) * t); } }, pt = (i, j, t) => [0, 1, 2].map(c => P[3 * i + c] + (P[3 * j + c] - P[3 * i + c]) * t);
  for (let i = 0; i < P.length / 3; i += 3) { const s = [0, 1, 2].map(k => P[3 * (i + k)] * nx - P[3 * (i + k) + 2] * ny + P[3 * (i + k) + 1] * nz - d), m = s.filter(v => v >= 0).length; if (!m) continue; if (m === 3) { for (let k = 0; k < 3; k++) hj(i + k, -1); continue; }
    const k = s.findIndex(v => m === 1 ? v >= 0 : v < 0), a = i + k, b = i + (k + 1) % 3, c = i + (k + 2) % 3, t1 = s[k] / (s[k] - s[(k + 1) % 3]), t2 = s[k] / (s[k] - s[(k + 2) % 3]); streger.push([pt(a, b, t1), pt(a, c, t2)]);
    if (m === 1) { hj(a, -1); hj(a, b, t1); hj(a, c, t2); } else { hj(a, b, t1); hj(b, -1); hj(c, -1); hj(a, b, t1); hj(c, -1); hj(a, c, t2); } }
  return {...ud, streger};
}

// Kortets huse er sat sammen af dele, og hver del har sine egne vægge. Dem, der står inde i en anden del, findes ikke i virkeligheden og tages ud.
// dele: [{p, z, tag(x, y)}], hvor z er højden på væggens top, og tag er højden på taget i et punkt. Væggene deles dér, hvor de går ind i en anden del.
export function udenSkillevægge(lister, dele) {
  const navne = Object.keys(lister), ud = Object.fromEntries(navne.map(k => [k, []])), N = lister.normal[0], ent = N instanceof Int8Array ? 127 : 1, boks = dele.map(({p}) => [Math.min(...p.map(q => q[0])) - .2, Math.max(...p.map(q => q[0])) + .2, Math.min(...p.map(q => q[1])) - .2, Math.max(...p.map(q => q[1])) + .2]), antal = lister.position[0].length / 9;
  for (let i = 0; i < antal; i++) { const t = Object.fromEntries(navne.map(k => { const [v, n] = lister[k]; return [k, [Array.from(v.subarray ? v.subarray(3 * i * n, 3 * (i + 1) * n) : v.slice(3 * i * n, 3 * (i + 1) * n)), n]]; })), nx = N[9 * i] / ent, ny = -N[9 * i + 2] / ent; let stk = [t];
    const lod = Math.abs(N[9 * i + 1] / ent) < .3; { const P = t.position[0], x0 = Math.min(P[0], P[3], P[6]), x1 = Math.max(P[0], P[3], P[6]), y0 = -Math.max(P[2], P[5], P[8]), y1 = -Math.min(P[2], P[5], P[8]);
      dele.forEach((D, j) => { const b = boks[j]; if (x1 < b[0] || x0 > b[1] || y1 < b[2] || y0 > b[3]) return; const del = (a, e, d, z) => { stk = stk.flatMap(q => [skær(q, a, e, d, z), skær(q, -a, -e, -d, -z)].filter(r => r.position.length).map(r => Object.fromEntries(navne.map(k => [k, [r[k], q[k][1]]])))); }; // (hver del af væggen prøves for sig)
        D.p.forEach((a, k) => { const c = D.p[(k + 1) % D.p.length], L = afst(a, c) || 1, e = [(c[1] - a[1]) / L, -(c[0] - a[0]) / L]; if (!lod || Math.abs(e[0] * nx + e[1] * ny) < .97) del(e[0], e[1], a[0] * e[0] + a[1] * e[1], 0); }); if (!lod) { stk = stk.filter(q => { const p = q.position[0], n = p.length / 3; let x = 0, y = 0, h = 0; for (let k = 0; k < n; k++) { x += p[3 * k] / n; h += p[3 * k + 1] / n; y -= p[3 * k + 2] / n; } return !(inde(D.p, x, y) && tilKant(D.p, [x, y]) > .03 && h < D.tag(x, y) - .15); }); return; } del(0, 0, D.z, 1); // et lavt tag, der fortsætter inde under et højere, findes heller ikke
        stk = stk.filter(q => { const p = q.position[0], n = p.length / 3; let x = 0, y = 0, h = 0; for (let k = 0; k < n; k++) { x += p[3 * k] / n; h += p[3 * k + 1] / n; y -= p[3 * k + 2] / n; } x += nx * .12; y += ny * .12; return !(inde(D.p, x, y) && h < (h < D.z ? D.z : D.tag(x, y))); }); }); }
    for (const q of stk) for (const k of navne) for (const v of q[k][0]) ud[k].push(v); }
  return ud;
}

// Bredde- og længdegrad til UTM zone 32 (EPSG:25832), som statens kort bruger
export function utm(la, lo) {
  const a = 6378137, f = 1 / 298.257222101, k = .9996, e2 = f * (2 - f), ep = e2 / (1 - e2), p = la * Math.PI / 180, s = Math.sin(p), c = Math.cos(p), t = Math.tan(p), N = a / Math.sqrt(1 - e2 * s * s), T = t * t, C = ep * c * c, A = (lo - 9) * Math.PI / 180 * c, M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * p - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * Math.sin(2 * p) + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * Math.sin(4 * p) - 35 * e2 ** 3 / 3072 * Math.sin(6 * p));
  return [5e5 + k * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep) * A ** 5 / 120), k * (M + N * t * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24 + (61 - 58 * T + T * T + 600 * C - 330 * ep) * A ** 6 / 720))];
}

// Punktet længst inde i en mangekant, hvor der er mest plads til en tekst
export function midtI(p, huller = []) {
  const X = p.map(q => q[0]), Y = p.map(q => q[1]); let x0 = Math.min(...X), x1 = Math.max(...X), y0 = Math.min(...Y), y1 = Math.max(...Y), b = null, d = -1;
  for (let om = 0; om < 4; om++) { const N = 14, dx = (x1 - x0) / N, dy = (y1 - y0) / N; for (let i = 0; i <= N; i++) for (let j = 0; j <= N; j++) { const q = [x0 + i * dx, y0 + j * dy]; if (!inde(p, ...q) || huller.some(h => inde(h, ...q))) continue; const e = Math.min(...[p, ...huller].map(k => tilKant(k, q))); if (e > d + 1e-6) { d = e; b = q; } } if (!b) return p[0]; x0 = b[0] - dx; x1 = b[0] + dx; y0 = b[1] - dy; y1 = b[1] + dy; }
  return b;
}

// Rummene i en plantegning. linjer er vægge [[a, b], ...], der må krydse hinanden og slutte lidt ved siden af hinanden. En væg, der ender midt på gulvet, deler ikke rummet.
// Giver [{p, areal, c}], hvor p er hjørnerne, og c er et godt sted til teksten.
export function rum(linjer, dele, luft = .36) {
  const P = [], knude = q => { let b = -1, d = luft; P.forEach((c, i) => { const e = afst(c, q); if (e < d) { d = e; b = i; } }); return b < 0 ? P.push(q) - 1 : b; }, ender = linjer.map((w, i) => w.map(q => { let c = q, d = luft; for (const v of linjer.slice(0, i)) { const l = påLinje(q, ...v), e = afst(l, q); if (e < d) { d = e; c = l; } } return knude(c); })); // en væg, der slutter lidt før en anden, føres helt hen til den
  const krydser = ([a, b], [c, d]) => { const n = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0]); if (Math.abs(n) < 1e-6) return null; const t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / n, u = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / n; return t > 0 && t < 1 && u > 0 && u < 1 ? [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])] : null; };
  linjer.forEach((v, i) => { for (let j = 0; j < i; j++) { const q = krydser(v, linjer[j]); if (q) knude(q); } });
  const nabo = P.map(() => new Set()); for (const [A, Z] of ender) { const L = afst(P[A], P[Z]); if (A === Z) continue; const s = []; P.forEach((q, i) => { if (i === A || i === Z || afst(q, påLinje(q, P[A], P[Z])) < luft) s.push([i === A ? 0 : i === Z ? L : Math.max(1e-6, Math.min(L - 1e-6, ((q[0] - P[A][0]) * (P[Z][0] - P[A][0]) + (q[1] - P[A][1]) * (P[Z][1] - P[A][1])) / L)), i]); }); s.sort((v, w) => v[0] - w[0]); for (let k = 1; k < s.length; k++) { nabo[s[k - 1][1]].add(s[k][1]); nabo[s[k][1]].add(s[k - 1][1]); } }
  for (let igen = true; igen;) { igen = false; nabo.forEach((n, i) => { if (n.size === 1) { const j = [...n][0]; n.clear(); nabo[j].delete(i); igen = true; } }); }
  const rund = nabo.map((n, i) => [...n].sort((a, b) => Math.atan2(P[a][1] - P[i][1], P[a][0] - P[i][0]) - Math.atan2(P[b][1] - P[i][1], P[b][0] - P[i][0]))), brugt = new Set(), ud = [], huller = [];
  rund.forEach((n, i) => { for (const j of n) { if (brugt.has(i + '>' + j)) continue; const r = []; let a = i, b = j; while (!brugt.has(a + '>' + b)) { brugt.add(a + '>' + b); r.push(a); const l = rund[b], k = (l.indexOf(a) + l.length - 1) % l.length; [a, b] = [b, l[k]]; } const p = r.map(k => P[k]), F = fortegn(p); if (F > .05) ud.push({p, areal: F, k: new Set(r)}); else if (F < -.05) huller.push({p, areal: -F, k: new Set(r)}); } });
  for (const h of huller) { const f = ud.filter(r => r.areal > h.areal && ![...h.k].some(k => r.k.has(k)) && inde(r.p, ...h.p[0])).sort((a, b) => a.areal - b.areal)[0]; if (f) { f.areal -= h.areal; (f.hul ??= []).push(h.p); } } // et lukket rum midt inde i et andet
  return ud.map(r => ({p: r.p, areal: r.areal, c: midtI(r.p, r.hul)})).filter(r => dele.some(p => inde(p, ...r.c)));
}

// En væg rejst op i fuld højde, med huller til døre og vinduer. åbninger: [{fra, til, bund, top}] langs væggen. Giver kasserne {fra, til, bund, top}, den skal bygges af.
export function vægKasser(L, højde, åbninger) {
  const s = [...new Set([0, L, ...åbninger.flatMap(o => [o.fra, o.til]).map(v => Math.max(0, Math.min(L, v)))])].sort((a, b) => a - b), ud = [];
  for (let i = 1; i < s.length; i++) { const fra = s[i - 1], til = s[i], m = (fra + til) / 2; if (til - fra < .005) continue; let z = 0; for (const o of åbninger.filter(o => o.fra < m && o.til > m).sort((a, b) => a.bund - b.bund)) { if (o.bund > z + .005) ud.push({fra, til, bund: z, top: Math.min(o.bund, højde)}); z = Math.max(z, o.top); } if (z < højde - .005) ud.push({fra, til, bund: z, top: højde}); }
  return ud;
}

// Hvor solen står på himlen. ms er tiden i UTC. højde er grader over horisonten, retning er grader fra nord med uret, H og de er solens timevinkel og deklination i radianer. Rammer inden for cirka 0,02 grader.
export function solen(ms, la, lo) {
  const R = Math.PI / 180, d = ms / 864e5 - 10957.5, g = (357.529 + .98560028 * d) * R, l = (280.459 + .98564736 * d + 1.915 * Math.sin(g) + .02 * Math.sin(2 * g)) * R, e = (23.439 - 3.6e-7 * d) * R, de = Math.asin(Math.sin(e) * Math.sin(l)), ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)), H0 = ((18.697374558 + 24.06570982441908 * d) % 24 * 15 + lo) * R - ra, H = Math.atan2(Math.sin(H0), Math.cos(H0)), p = la * R;
  return {H, de, højde: Math.asin(Math.sin(p) * Math.sin(de) + Math.cos(p) * Math.cos(de) * Math.cos(H)) / R, retning: (Math.atan2(-Math.cos(de) * Math.sin(H), Math.cos(p) * Math.sin(de) - Math.sin(p) * Math.cos(de) * Math.cos(H)) / R + 360) % 360};
}
// Dansk tid til UTC, også hen over sommertid. dato er '2027-06-21', min er minutter efter midnat
export function danskTid(dato, min) { const t = Date.parse(dato + 'T00:00:00Z') + min * 6e4, f = ms => Date.parse(new Date(ms).toLocaleString('sv-SE', {timeZone: 'Europe/Copenhagen'}).replace(' ', 'T') + 'Z') - Math.floor(ms / 1e3) * 1e3, u = t - f(t - 36e5); return u; }
// Hvornår solen står op og går ned den dag, i minutter efter midnat dansk tid
export function solOpNed(dato, la, lo) { let op = null, ned = null, før = solen(danskTid(dato, 0), la, lo).højde; for (let m = 1; m <= 1440; m++) { const h = solen(danskTid(dato, 0) + m * 6e4, la, lo).højde; if (før < -.833 && h >= -.833) op = m; if (før >= -.833 && h < -.833) ned = m; før = h; } return {op, ned}; }
