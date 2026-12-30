# Kortdata og vilkår

Koden er under MIT-licensen (se `LICENSE`). Kortdata har deres egne vilkår, og kilderne skal altid kunne ses på siden under "Om kortet".

| Hvad | Kilde | Vilkår |
|---|---|---|
| Veje, huse, søer, områder og navne | OpenStreetMaps bidragydere | [ODbL](https://opendatacommons.org/licenses/odbl/). Data, der er lavet ud fra OpenStreetMap, skal deles under samme licens. Det gælder også `side/horsens.json`. |
| Terræn | Danmarks Højdemodel, Klimadatastyrelsen, via Mapterhorn | Kilden skal nævnes |
| Trækroner | Meta og World Resources Institute | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Målte huse: tagform, højde, farver og solceller | Skråfoto 2025, DMI, Kort og Grunddata | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selve billederne ligger ikke i projektet. Husenes omrids er fra OpenStreetMap (ODbL). |
| Målt jord: græs, veje, fliser, grus, baner, træer, buske og hække | Skråfoto 2025, DMI, Kort og Grunddata | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Billederne i `side/jord/` er farveflader, der er regnet ud fra luftfotoet. Banernes omrids er fra OpenStreetMap (ODbL). |
| Skel (mangler endnu) | Matriklen, via [Datafordeleren](https://datafordeler.dk) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## Målte huse
De fleste huse på kortet er skønnet ud fra deres type. I nogle områder er de målt på [Skråfoto](https://skraafoto.dataforsyningen.dk), Danmarks frie luftfotos. De ligger i `data/huse/<område>.json` og slås til med `maalte_huse` i byens fil.

Hvert hus har sit nummer fra OpenStreetMap og en eller flere dele, som regel firkanter. `r` foran nummeret betyder, at huset er en relation, fx fordi det har en gårdhave. `ny` betyder, at huset mangler på OpenStreetMap og er tegnet efter luftfotoet. Alle mål er i decimeter, regnet mod øst og nord fra byens midte:
```json
"123456789": {"mur": "#c4a56f", "dele": [{"p": [41200,5610, 41350,5610, 41350,5690, 41200,5690], "t": "saddel", "e": 24, "r": 21, "f": "#a24f38", "s": [[0,20,60,15,85]]}]}
```
- `p`: hjørnerne mod uret. Tagryggen ligger langs den første side
- `t`: `flad`, `saddel`, `valm`, `ensidig` (stiger fra den første side) eller `form` (taget står i `flader`)
- `e` og `r`: højden op til tagskægget og fra tagskægget til tagryggen
- `f` og `mur`: farven på tag og mur
- `s`: solceller som tagside (0 eller 1), start og slut langs huset og op ad taget, i procent

En del kan også have:
- `mur`: sin egen murfarve
- `blind`: siderne uden vinduer, talt fra 0
- `flader`: egne flader til tage, der ikke passer i en af formerne: farve og derefter hjørner som øst, nord og højde over jorden. Se Stensballeskolen (`105274250`) som eksempel

`data/huse/<område>.csv` er listen over alle adresser i området med status for hvert hus.

## Målt jord
I `data/jord/<område>.json.gz` ligger jorden, som den ser ud på luftfotoet. Den slås til med `maalt_jord` i byens fil og består af:
- `kanter`: skarpe kanter mellem græs og faste flader, delt i felter på 125 meter
- `traeer`: øst, nord, højde, kronens radius, farve og art for hvert træ og hver busk
- `haekke`: farve, bredde og højde for hver hæk, og derefter hækkens linje som øst og nord for hvert knæk
- `farver`: de farver, tallene i `traeer` og `haekke` peger på. De er målt på billedet
- `daekning`: det område, der er målt

Farverne ligger i `side/jord/` som et billede for hver 500 meter: det grønne til venstre og de faste flader til højre. Biler, skygger og tage er taget væk, og hullerne er fyldt ud med farven fra samme slags jord ved siden af. **Højden på buske og hække, træernes art og jorden under trækroner er et skøn**, for det kan man ikke se på et luftfoto.

Arterne er 0 lind, 1 eg, 2 birk, 3 gran, 4 søjleformet træ, 5 æbletræ, 6 busk og 7 bred busk. De bliver bygget i `side/planter.js`.

## Målte veje
I `data/veje/<område>.json` ligger vejene som midterlinjer i meter fra byens midte. Filen skal have samme navn som filen med den målte jord, så bliver den brugt af sig selv. For hver vej kan der stå:
- `asfalt`: kørebanens bredde, enten ét tal eller flere tal jævnt fordelt hen ad vejen
- `fortov`: fortovets bredde til venstre og til højre, set i linjens retning
- `striber`: `midt`, `kant` og `cykel`
- `maerker`: fodgængerfelter, bump og hajtænder med sted, retning og længde
- `bredde`: bredden på en sti
- `belaegning`: `grus`, hvis vejen eller stien ikke har asfalt

`data/vejflader.py` laver linjerne til flader med runde hjørner, kantsten og fortov.

`fint_terraen` i byens fil giver områder, hvor terrænet har et punkt for hver 3 meter i stedet for hver 12,5 meter. Det henter `hent.py` selv.

## Skel
Skel hentes fra Matriklen på Datafordeleren. Det er gratis, men kræver en nøgle, som man selv opretter. **Nøglen må aldrig ligge i projektet.**

Når du har jordstykkerne som en GeoJSON-fil med bredde- og længdegrader (EPSG:4326):
```bash
python data/skel.py horsens jordstykker.geojson
```
Så dukker valget "Vis skel" op på siden. Skel på et kort er vejledende. Kun en landinspektør kan fastslå, hvor et skel går.

Brug ikke data fra Google Maps, Google Street View, Krak eller andre lukkede kort. Deres vilkår passer ikke med et åbent projekt.
