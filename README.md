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
Læs [CONTRIBUTING.md](CONTRIBUTING.md). Man behøver ikke kunne programmere: kortet bygges af OpenStreetMap, så en rettelse dér kommer med, næste gang byen bliver bygget.

## Hvor langt er vi?
- [x] Horsens: 17 × 14 km med Torvet i midten, søgning, gåtur og kørsel
- [x] Mål og tegn: afstand, areal, væg til væg, streger, flader, kasser og tekst. Det gemmes i browseren og kan gemmes som fil
- [x] Link fra et sted på kortet til OpenStreetMap, så man kan rette eller tilføje noget
- [x] Stensballe: tagform, højde, farver og solceller målt på skråfotos for hvert hus. Se [listen med alle veje og husnumre](data/huse/stensballe.md)
- [x] Stensballe: terræn, græs, veje, fortove, stier, baner, træer og hække målt på luftfoto. Stensballeskolen og Stensballehallen er bygget i hånden efter billederne
- [ ] Resten af Horsens målt på samme måde
- [ ] Skel: siden kan vise dem, men dataene mangler (se [DATA.md](DATA.md))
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
  - `bil.js`: bilernes form og fysik. `folk.js`: mennesker. `lyd.js`: lyd
  - `horsens.json`: byen, lavet af `data/byg.py`. `jord/`: jordens farver, hvor de er målt
  - `three.js`: tegnebiblioteket three.js r187
- `data/byer/` beskriver byerne: midte, størrelse og særlige huse
- `data/hent.py` henter rådata til en by, og `data/byg.py` laver byen ud fra dem. Rådata ligger i `data/raa/` og er ikke med i projektet
- `data/skel.py` laver skel til en by ud fra en fil med jordstykker
- `proever/skud.mjs` tager billeder og kører prøver i Chrome

## Licens
Koden er under [MIT](LICENSE). Kortdata har egne vilkår, se [DATA.md](DATA.md).
