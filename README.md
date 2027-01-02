# Vi bygger Danmark

Et kort over Danmark i 3D, som man kan gå og køre rundt i. Det kører i en almindelig browser, også på telefonen, og der skal ikke installeres noget.

Kortet skal give et overblik over ens nabolag, og alle skal kunne hjælpe med at bygge det. Første by er **Horsens**. Målet er hele landet, bygget i fællesskab. Projektet er et hobbyprojekt, og alle må være med.

**[Åbn kortet](https://wackeyssl.github.io/vi-bygger-danmark/)**

## Prøv det på din egen computer
```bash
cd side && python3 -m http.server 8787
```
Åbn http://127.0.0.1:8787/

## Vær med
Læs [CONTRIBUTING.md](CONTRIBUTING.md). Man behøver ikke kunne programmere: kortets navne, veje og områder kommer fra OpenStreetMap, så en rettelse dér kommer med, næste gang byen bliver bygget.

Vil du bygge huse, så følg **[opskriften](data/OPSKRIFT.md)**. Den går trin for trin fra et tomt felt til huse med de rigtige vinduer, døre, hække og veje, og du kan bruge den AI, du plejer.

## Hvor langt er vi?
- [x] Horsens: 17 × 14 km med Torvet i midten, søgning, gåtur og kørsel
- [x] Mål og tegn: afstand, areal, væg til væg, streger, flader, kasser og tekst. Det gemmes i browseren og kan gemmes som fil
- [x] Søg på en adresse, eller tryk på et hus: grund, mål og snit, links til BBR, Skråfoto og kommunens byggesager, og et link, der åbner kortet ved huset
- [x] Plantegning med ydermure, hvor man selv tegner vægge, døre, vinduer og navne på rum. Væggene står også i huset, når man tager taget af
- [x] Del en indretning med alle. Når den er godkendt, kan andre vælge den på huset og lave deres egen kopi
- [x] Sol og skygge på en valgt dag og tid
- [x] Link fra et sted på kortet til OpenStreetMap, så man kan rette eller tilføje noget
- [x] Alle huse i Horsens på statens opmålte omrids
- [x] Skel for hele Horsens: vælg "Vis skel"
- [x] Stensballe: tagform, højde, farver og solceller målt på luftfotos for hvert hus. Se [listen med alle veje og husnumre](data/huse/stensballe.md)
- [x] Stensballe: terræn, græs, veje, fortove, stier, baner, træer og hække målt på luftfoto. Stensballeskolen og Stensballehallen er bygget i hånden efter billederne
- [x] En opskrift, så alle kan bygge et felt på 250 gange 250 meter. Hele Stensballe er bygget efter den
- [x] Stensballe efter opskriften: vinduer, døre og tagvinduer læst på luftfoto for 3.746 huse, målte hække og rigtige striber
- [ ] Stensballe: skure, carporte og andre bygninger under 30 kvadratmeter er stadig et skøn
- [ ] Resten af Horsens målt på samme måde
- [x] Et script, der henter og bygger en anden by (se [CONTRIBUTING.md](CONTRIBUTING.md))
- [ ] Siden er stadig skrevet til Horsens: titlen og stedet, man starter
- [ ] Kortet delt i felter, som hentes, når man nærmer sig dem
- [ ] By nummer to
- [ ] Kendte bygninger bygget i hånden
- [ ] Hele Danmark

## Mapperne
- `side/` er hele siden: rene webfiler uden byggetrin
  - `app.js`: kort, gang, kørsel, kameraer, søgning og styring
  - `by.js`: jord, veje, huse, vand, himmel og lys
  - `planter.js`: træer, buske og hække
  - `vaerktoej.js`: mål, tegn og skel
  - `husvalg.js`: det valgte hus med adresse, søgning, link, snit, mål, sol og skygge. `plantegning.js`: plantegningen. `indretning.js`: teksten, som delte indretninger sendes i. `husmaal.js`: regningen bag
  - `bil.js`: bilernes form og fysik. `folk.js`: mennesker. `lyd.js`: lyd
  - `horsens.json`: byen, lavet af `data/byg.py`. `horsens-adresser.json`: adresserne, lavet af `data/adresser.py`. `horsens-indretninger.json`: delte indretninger, som `data/indretninger.mjs` lægger ind. `jord/`: jordens farver, hvor de er målt
  - `three.js`: tegnebiblioteket three.js r187
- `data/byer/` beskriver byerne: midte, størrelse og særlige huse
- `data/hent.py` henter rådata til en by, og `data/byg.py` laver byen ud fra dem. Rådata ligger i `data/raa/` og er ikke med i projektet
- `data/orto.py` henter et skarpt luftfoto af et område, og `data/tegn.py` tegner hække, veje, indkørsler og haver efter det med lige linjer
- `data/hent_geo.py` henter omrids, skel og opmålte vejkanter fra Dataforsyningen (kræver en gratis nøgle), og `data/skel.py` gør skellene klar til siden
- `data/bygninger.py`, `data/tage.py` og `data/huse.py` måler husenes tage på luftfotos. `data/former.py` deler et hus i hovedhus og fløje
- `data/felt.py` måler et felt med `data/hoejder.py`, `data/haekke.py` og `data/maerker.py`, og `data/ark.py` laver ark af husene. Det sker efter [opskriften](data/OPSKRIFT.md), og `data/tjek.py` finder fejl. `data/foto.py`, `data/felter.py` og `data/detaljer.py` er fælles kode
- `data/vejting.py` og `data/striber.py` måler vejenes heller, fortov og striber, og `data/vejflader.py` tegner dem med kantsten og efter vejreglerne. Det sker efter [opskriften for veje](data/VEJE.md). `data/vejtjek.py` og `data/vejlup.py` lægger resultatet oven på luftfotoet, så man kan se, om det passer
- `proever/skud.mjs` tager billeder og kører prøver i Chrome. `proever/husmaal.mjs` prøver regningen på huse, `proever/indretning.mjs` prøver delte indretninger, og `proever/husvalg.mjs computer` (eller `telefon`) trykker på huse og prøver søgning, link, panel, snit, plantegning og sol. Sæt en mappe og `1`, `2` eller `3` bagefter for at tage billeder og kun køre en del af prøverne

## Licens
Koden er under [MIT](LICENSE). Kortdata har egne vilkår, se [DATA.md](DATA.md).
