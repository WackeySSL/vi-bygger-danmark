# Kortdata og vilkår

Koden er under MIT-licensen (se `LICENSE`). Kortdata har deres egne vilkår, og kilderne skal altid kunne ses på siden under "Om kortet".

| Hvad | Kilde | Vilkår |
|---|---|---|
| Veje, søer, områder, navne og husenes brug | OpenStreetMaps bidragydere | [ODbL](https://opendatacommons.org/licenses/odbl/). Data, der er lavet ud fra OpenStreetMap, skal deles under samme licens. Det gælder også `side/horsens.json`. |
| Adresser: vej, nummer, postnummer og by | OpenStreetMaps bidragydere, som har dem fra Danmarks Adresseregister | [ODbL](https://opendatacommons.org/licenses/odbl/). Det gælder også `side/horsens-adresser.json`. Der er ingen navne på mennesker i filen |
| Terræn | Danmarks Højdemodel, Klimadatastyrelsen, via Mapterhorn | Kilden skal nævnes |
| Trækroner | Meta og World Resources Institute | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Husenes omrids og vejenes kanter | GeoDanmark, via [Dataforsyningen](https://dataforsyningen.dk) | [CC BY 4.0](https://www.geodanmark.dk/brugeradgang/vilkaar-for-data-anvendelse/). Nævnes som "@geodanmark" |
| Målte tage: form, højde, farver og solceller | Skråfoto 2025, DMI, Kort og Grunddata | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selve billederne ligger ikke i projektet |
| Målt jord: græs, veje, fliser, grus, baner, træer, buske og hække | Skråfoto 2025, DMI, Kort og Grunddata | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Billederne i `side/jord/` er farveflader, der er regnet ud fra luftfotoet. Banernes omrids er fra OpenStreetMap (ODbL). |
| Målte veje: heller, bump, fortovets slags og striber | GeoDanmark (heller og foden af bump) og Skråfoto 2025, DMI, Kort og Grunddata (fortov og striber). Vejenes midterlinjer er fra OpenStreetMap | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) og [ODbL](https://opendatacommons.org/licenses/odbl/). Stribernes mål følger [bekendtgørelse nr. 426 af 13/04/2023](https://www.retsinformation.dk/eli/lta/2023/426) |
| Små ting: havemøbler, trampoliner, drivhuse, legeredskaber, mål og flagstænger | Læst på Skråfoto 2025, DMI, Kort og Grunddata. Nogle bænke, borde, skraldespande og broer er fra OpenStreetMap, og drivhusenes omrids er tit fra GeoDanmark | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) og [ODbL](https://opendatacommons.org/licenses/odbl/). Det gælder `side/horsens-smaating.json`. |
| Skel | Matriklen, via [Dataforsyningen](https://dataforsyningen.dk) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## Nøglen
Skel, omrids, vejkanter og luftfotos er gratis, men kræver en nøgle, som man selv laver på [auth.dataforsyningen.dk/manage/keys](https://auth.dataforsyningen.dk/manage/keys). Den skal have adgang til Skråfoto, Matrikelkortet, GeoDanmark og Download-API. Scripts spørger efter nøglen, eller de kan få en fil med den. **Nøglen må aldrig ligge i projektet.** Har man flere nøgler i filen, bruges den første, der har adgang.

## Husene
Alle huse står på statens opmålte omrids (GeoDanmark). OpenStreetMap giver kun navne, brug og antal etager, for dens omrids mangler tit garager og tilbygninger. De fleste tage på kortet er skønnet ud fra husets type og størrelse. I nogle områder er de målt:
```
python data/hent_geo.py horsens              # omrids, skel og vejkanter til hele byen
python data/orto.py horsens stensballe       # luftfoto set lige ovenfra
python data/bygninger.py horsens stensballe  # tagkanternes højde
python data/tage.py horsens stensballe       # måler tagene, tager cirka 20 minutter
python data/huse.py horsens stensballe       # laver data/huse/stensballe.json
python data/byg.py horsens
```
`data/tage.py` bruger, at hvert hus er fotograferet ovenfra fra op til otte steder. Et punkt på taget ligger i den højde, hvor alle fotos viser det samme. Scriptet deler omridset i hovedhus og fløje, prøver mange tagformer og vælger den, som fotoene er mest enige om.

Husene ligger i `data/huse/<område>.json` og slås til med `maalte_huse` i byens fil. Hvert hus har `g` og sit nummer fra GeoDanmark og en eller flere dele, som regel firkanter. Huse uden `g` er bygget i hånden og har nummeret fra OpenStreetMap. Alle mål er i decimeter, regnet mod øst og nord fra byens midte:
```json
"g1038019513": {"mur": "#c4a56f", "dele": [{"p": [41200,5610, 41350,5610, 41350,5690, 41200,5690], "t": "saddel", "z": 184, "r": 21, "f": "#a24f38", "s": [[0,20,60,15,85]]}]}
```
- `p`: væggenes hjørner mod uret. Tagryggen ligger langs den første side
- `t`: `flad`, `saddel`, `valm`, `ensidig` (stiger fra den første side) eller `form` (taget står i `flader`)
- `z`: væggens top i højde over havet. Huse bygget i hånden kan i stedet have `e`, som er højden over jorden
- `r`: fra væggens top til tagryggen
- `f` og `mur`: farven på tag og mur
- `s`: solceller som tagside (0 eller 1), start og slut langs huset og op ad taget, i procent

En del kan også have:
- `mur`: sin egen murfarve
- `stil`: hustype, fx 5 for garage og udhus uden vinduer
- `blind`: siderne uden vinduer, talt fra 0
- `flader`: egne flader til tage, der ikke passer i en af formerne: farve og derefter hjørner som øst, nord og højde over jorden. Se Stensballeskolen (`105274250`) som eksempel

**Vinduer, døre og skorstene er et skøn, medmindre huset er læst.** De læste huse ligger i `data/detaljer/<område>/<felt>.json`. Kunne ingen vægge læses på et hus over 100 kvadratmeter, fordi de ligger i skygge, under udhæng eller bag træer, får væggene skønnede vinduer, mens det, der er læst på taget, stadig bruges. [Opskriften](data/OPSKRIFT.md) fortæller, hvad der står i dem, og hvordan man læser et hus. `data/huse/<område>.csv` er listen over alle adresser i området med husets nummer.

## Målt jord
`data/orto.py` henter et skarpt luftfoto af et område fra Skråfoto og `data/tegn.py` tegner jorden efter det og de opmålte skel og vejkanter:
```
python data/hent_geo.py horsens
python data/orto.py horsens stensballe
python data/tegn.py horsens stensballe
python data/byg.py horsens
```
Billedet har et ekstra lag med infrarødt lys, som planter kaster kraftigt tilbage. Derfor kan man se forskel på græs og belægning. Vejenes kanter er de opmålte. Hækkene står i skellet, dér hvor fotoet viser en hæk. Indkørsler og terrasser følger huset.

Resultatet ligger i `data/jord/<område>.json.gz` og slås til med `maalt_jord` i byens fil:
- `haekke`: farve, bredde og højde for hver hæk, og derefter øst og nord for hver ende
- `belaegning`: slagsen (`graa` sten, `lys` flise, `roed` tegl eller `jord`, som er grus og træ), kanten som øst og nord for hvert hjørne, og derefter eventuelle huller
- `vejnet`: de opmålte flader for `asfalt`, `vejgrus`, `fortov`, `sti` og `stigrus`
- `traeer`: øst, nord, højde, kronens radius, farve og art for hvert træ og hver busk
- `farver`: de farver, tallene i `traeer` og `haekke` peger på. De er målt på billedet
- `daekning`: det område, der er målt

I `side/jord/` ligger farven på marker og enge som et billede for hver 500 meter. Træer og skygger er taget ud, og hullerne er fyldt med farven ved siden af. **Højden på buske og hække, træernes art og jorden under trækroner er et skøn**, for det kan man ikke se på et luftfoto.

Arterne er 0 lind, 1 eg, 2 birk, 3 gran, 4 søjleformet træ, 5 æbletræ, 6 busk og 7 bred busk. De bliver bygget i `side/planter.js`.

## Målte felter
Hække, planter og striber i `data/jord/` er første bud for hele området. Et felt på 250 gange 250 meter, der er målt efter [opskriften](data/OPSKRIFT.md), ligger i `data/felter/<område>/<felt>.json` og erstatter det første bud dér:
- `haekke`: farve, bredde, højde, øst og nord for den ene ende og øst og nord for den anden
- `traeer`: som ovenfor
- `maerker`: kanten af hver hvid stribe på vejen
- `graes`: steder, hvor statens vejkant går ud over græs. Dér bliver vejen skåret til
- `felt`: feltets sydvestlige hjørne og bredde

Højden er målt ved at se, hvor syv-otte lodrette fotos er enige. En hæk skal være grøn, smal, lige og mellem 0,65 og 4,4 meter høj.

## Målte farver, tage og solceller
Disse filer gælder et helt område og laves efter [opskriften](data/OPSKRIFT.md). Alt er målt på Skråfoto:
- `data/felter/<område>_loev.json`: den farve, træer og hække har på fotoet
- `data/felter/<område>_asfalt.json`: et punkt inde i hver stor flade med mørk asfalt (p-pladser), og fladernes farve på fotoet. `byg.py` giver de flader klassen `moerk`, og `maerker.py` måler båsene på dem
- `data/mure/<område>.json`: væggens farve for hver del af huset, `{hus: {del: "#rrggbb"}}`. Farven er taget 0,9 til 2,2 meter over jorden og regnet om til en væg i sol
- `data/tagslags/<område>.json`: hvad de skrå tage er lagt med, `{hus: {del: tal}}`: 1 tegl, 4 stål eller bølgeplader, 6 glat (pap, skifer og glatte plader)
- `data/solceller/<område>.json`: solceller som felter på tagsiden, `{hus: {del: [[side, fra, til, nede, oppe]]}}` i procent af tagsiden. Ved siden af ligger de tre lister med det, der er set efter på fotoet (`_nej`, `_ja` og `_blaa`)

**Det er ikke sikkert:** tagslagsen er rigtig for cirka 8 af 10 grå tage. Solcellerne er set efter én for én, men scriptet overser mange anlæg, især dem, der er lige så mørke som taget, og dem på flade tage. En væg, der kun ses i skygge, får farven fra husets største del.

## Målte veje
I `data/veje/<område>.json` ligger vejene som midterlinjer i meter fra byens midte. Filen skal have samme navn som filen med den målte jord, så bliver den brugt af sig selv. For hver vej kan der stå:
- `asfalt`: kørebanens bredde, enten ét tal eller flere tal jævnt fordelt hen ad vejen
- `fortov`: fortovets bredde til venstre og til højre, set i linjens retning
- `striber`: `midt`, `kant` og `cykel`
- `maerker`: fodgængerfelter, bump og hajtænder med sted, retning og længde
- `bredde`: bredden på en sti
- `belaegning`: `grus`, hvis vejen eller stien ikke har asfalt

`data/tegn.py` lægger linjerne midt mellem de opmålte vejkanter, og `data/vejflader.py` laver dem til flader med kantsten og fortov. `data/vejhoejde.py` giver vejene en jævn højde på langs og gør dem flade på tværs, så de ikke følger hver lille bule i terrænet.

Kantsten, fortovets slags og striber ligger i fire filer ved siden af, som laves efter [opskriften for veje](data/VEJE.md):
- `data/veje/<område>_ting.json`: heller, riste, master og foden af bump fra statens kort, og fortovets slags (fliser, asfalt eller græs) for hver 6 meter, målt på luftfotoet. Laves af `data/vejting.py`
- `data/veje/<område>_striber.json`: striberne, genkendt og sat på reglernes mål: linjer på langs med bredde og takt, fodgængerfelter, tern ved bump og hajtænder. Laves af `data/striber.py`
- `data/veje/<område>_skraa.json`: svar fra skråfotos dér, hvor de andre målinger er i tvivl. Laves af `data/vejskraa.py`
- `data/veje/<område>_kant.json`: hvor mange cm jorden springer op ved kørebanens kant, målt i højdemodellen. Laves af `data/kantmaal.py`
- `data/veje/<område>_pbaase.json`: p-båsenes streger. Laves af `data/pbaase.py`
- `data/veje/<område>_broer.json`: broernes åbning, bredde og stil. Laves af `data/broer.py`
- `data/veje/<område>_udstyr.json`: gadelygter og vejskilte. Laves af `data/vejudstyr.py`
- `data/smaating/<område>/<felt>.json`: små ting, læst på fotoet. Samles af `data/smaating.py` til `side/<by>-smaating.json`
- `data/veje/<område>_ret.json`: rettelser lavet i hånden. De lægges oven på de to andre filer og overlever, at scriptene køres igen

**Det er ikke sikkert:** fortovets slags er et skøn ud fra farven. Striber, der ikke kan genkendes (pile, symboler og spærreflader), tegnes, som de er målt på fotoet.

`fint_terraen` i byens fil giver områder, hvor terrænet har et punkt for hver 1,5 meter i stedet for hver 12,5 meter. Det henter `hent.py` selv.

## Adresser
```
python data/adresser.py horsens
```
Scriptet henter adresserne fra OpenStreetMap, og siden henter dem først, når man trykker på et hus. BBR, Skråfoto og byggesager vises ikke på siden. De åbner hos myndigheden selv, for BBR kræver en nøgle, Skråfoto en konto og byggesager MitID.

## Skel
```
python data/hent_geo.py horsens
python data/skel.py horsens
```
Så dukker valget "Vis skel" op på siden. Skel på et kort er vejledende. Kun en landinspektør kan fastslå, hvor et skel går.

Brug ikke data fra Google Maps, Google Street View, Krak eller andre lukkede kort. [Googles vilkår](https://cloud.google.com/maps-platform/terms) forbyder at tegne af efter dem, både i hånden og med AI. [Opskriften](data/OPSKRIFT.md) har en liste over, hvad vi må bruge.
