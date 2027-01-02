// Lægger en godkendt indretning ind på kortet eller tager den ud igen. Køres af .github/workflows/indretning.yml, når en sag får mærket "godkendt" eller "fjern".
//   node data/indretninger.mjs tilfoej <sagens nummer> < teksten
//   node data/indretninger.mjs fjern <sagens nummer>
import fs from 'fs'; import path from 'path'; import {læs, sætInd, somFil} from '../side/indretning.js';
const side = path.resolve(import.meta.dirname, '../side'), [, , gør, nr] = process.argv, id = Number(nr), hent = f => fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')).liste : [];
try {
  if (!Number.isInteger(id) || id < 1) throw new Error('Sagens nummer mangler');
  if (gør === 'tilfoej') { const d = læs(fs.readFileSync(0, 'utf8')), by = path.join(side, d.by + '.json'); if (!fs.existsSync(by) || !fs.existsSync(path.join(side, d.by + '-adresser.json'))) throw new Error('Byen findes ikke på kortet'); const fil = path.join(side, d.by + '-indretninger.json'); fs.writeFileSync(fil, somFil(sætInd(hent(fil), d, id, new Date().toISOString().slice(0, 10)))); console.log(`"${d.navn}" er lagt på kortet.`); }
  else if (gør === 'fjern') { let n = 0; for (const f of fs.readdirSync(side).filter(f => f.endsWith('-indretninger.json'))) { const p = path.join(side, f), l = hent(p), rest = l.filter(q => q.id !== id); if (rest.length < l.length) { n++; fs.writeFileSync(p, somFil(rest)); } } console.log(n ? 'Indretningen er taget af kortet.' : 'Indretningen var ikke på kortet.'); }
  else throw new Error('Skriv tilfoej eller fjern');
} catch (e) { console.log('Det gik ikke: ' + e.message); process.exit(1); }
