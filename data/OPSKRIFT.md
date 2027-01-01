# Opskriften: sådan bygger du et område

Her står, hvordan et område går fra tomt kort til huse med de rigtige tage, vinduer, døre, hække og veje. Du kan gøre det selv eller sammen med den AI, du plejer at bruge. Alt kommer fra offentlige danske data.

Området er delt i **felter på 250 gange 250 meter**. Ét felt er én opgave. Hvert felt har sine egne to filer, så mange kan bygge på samme tid uden at komme i vejen for hinanden:

| Fil | Indhold | Hvem laver den |
|---|---|---|
| `data/felter/<område>/<felt>.json` | hække, buske, træer, striber og det rigtige forløb af vejens kant | scripts |
| `data/detaljer/<område>/<felt>.json` | vinduer, døre, porte, mur og tag på hvert hus | dig eller din AI |

Et felt hedder fx `7_2`: nummer 7 mod øst og nummer 2 mod nord fra områdets sydvestlige hjørne, talt fra 0.

## Hvad må vi måle efter?

| Kilde | Må vi? | Bruges til |
|---|---|---|
| **Skråfoto** (staten) | Ja, når kilden nævnes | Tage, vægge, vinduer, hække, træer og striber. Alt er fotograferet ovenfra og fra fire sider |
| **GeoDanmark** og **Matriklen** (staten) | Ja, når kilden nævnes | Husenes omrids, vejkanter og skel |
| **Danmarks Højdemodel** (staten) | Ja, når kilden nævnes | Terræn |
| **OpenStreetMap** | Ja, når kilden nævnes og data deles på samme vilkår | Navne, stier og husenes brug |
| **Dine egne fotos** fra offentlig vej | Ja, uden personer og nummerplader | Det, Skråfoto ikke kan se |
| **Panoramax** (åbne gadefotos) | Ja, når kilden nævnes. Se vilkårene på det enkelte foto | Det samme |
| **Mapillary** (gadefotos) | Ja, som opslag: højst 5-10 fotos pr. vej, når kilden nævnes | Se, hvordan vejen er bygget op: kantsten, fortov, striber og bump. Reglerne står under tabellen |
| **Google Maps, Street View og Google Earth** | **Nej** | Det er forbudt at tegne af efter dem, også i hånden og også med AI |
| **Krak, Apple Kort og andre lukkede kort** | **Nej** | |

Et felt, der er tegnet efter en lukket kilde, bliver ikke taget med.

### Gadefotos fra Mapillary
Luftfotos viser ikke, hvor høj en kantsten er, eller om et fortov er fliser eller asfalt. Det gør et foto taget nede fra vejen. Mapillarys fotos må bruges til det på disse vilkår:
- Se **højst 5-10 fotos pr. vej**. Fotoene er opslag. Hent aldrig alle fotos i et område, og lad ikke et script støvsuge siden
- Se dem på [mapillary.com](https://www.mapillary.com/app), eller hent dem gennem Mapillarys officielle adgang med din egen gratis nøgle. Nøglen må aldrig ligge i projektet
- Læg ikke fotoene ind i projektet. Skriv kun, hvad du så, fx "lys kantsten, et bånd asfalt og bagest en række fliser"
- Nævn kilden: "Mapillary, CC BY-SA 4.0"
- Fjern aldrig sløring, og skriv aldrig om personer, nummerplader eller andet privat
- Fotoene kan være flere år gamle. Er gadefotoet og luftfotoet uenige, gælder luftfotoet

## Det skal du bruge
- Python 3 og pakkerne: `pip install -r data/krav.txt`
- En gratis nøgle fra [Dataforsyningen](https://auth.dataforsyningen.dk/manage/keys). [DATA.md](../DATA.md) fortæller, hvad den skal have adgang til. Gem den i en fil **uden for projektet**, fx `~/noegle.txt`. Vis den aldrig til andre, og giv den ikke til din AI

I eksemplerne er byen `horsens`, området `stensballe` og feltet `7_2`.

## Tid og pris
Målt på en almindelig bærbar computer i december 2026:

| Trin | Et felt | Hele Stensballe (90 felter med huse) |
|---|---|---|
| Højde, hække, striber og ark | cirka halvandet minut | cirka to timer |
| Læsning med en AI | cirka 15 sekunder og 16.000 tokens pr. hus | 3.746 bygninger over 30 kvadratmeter: cirka 60 millioner tokens og godt en time med 30 til 50 læsere på én gang |
| Farver, tage og solceller | | cirka ti minutter, når fotoene er hentet, og ti ark med solceller at se efter |
| Prøv, byg og sammenlign | cirka ti minutter | |

Læsningen er det store arbejde. Derfor er det den, vi skal være mange om.

## 1. Vælg et felt
Denne liste viser felterne, og hvad der mangler:
```bash
python data/tjek.py stensballe status
```
Se også under **Issues**, om nogen er i gang med feltet. Er det frit, så opret en sag, der hedder "Stensballe 7_2", så andre kan se det.

## 2. Er området nyt?
Findes `data/huse/<område>.json` allerede, så gå til trin 3. Ellers skal området gøres klar. Det gøres én gang:
1. Skriv området ind i `data/byer/<by>.json`: navnet i både `maalte_huse` og `maalt_jord`, og hjørnerne `[vest, syd, øst, nord]` i `fint_terraen`. Tallene er meter fra byens midte. Området skal være kvadratisk, og siden skal kunne deles med 250
2. Kør scripts i denne rækkefølge:
```bash
python data/hent.py horsens
python data/byg.py horsens                                 # gør terrænet klar
python data/hent_geo.py horsens ~/noegle.txt               # omrids, skel og vejkanter
python data/orto.py horsens stensballe ~/noegle.txt        # luftfoto
python data/bygninger.py horsens stensballe ~/noegle.txt   # tagkanternes højde
python data/tage.py horsens stensballe ~/noegle.txt        # måler alle tage
python data/huse.py horsens stensballe                     # husene som firkanter med tag
python data/tegn.py horsens stensballe                     # græs, belægning og veje
```

## 3. Mål feltet
```bash
python data/felt.py horsens stensballe 7_2 --noegle ~/noegle.txt      # hække, buske, træer og striber, cirka et minut
python data/ark.py horsens stensballe 7_2 --noegle ~/noegle.txt       # ét ark pr. hus
```
`felt.py` kører tre scripts efter hinanden: `hoejder.py` (højden på alt), `haekke.py` (hække, buske og træer) og `maerker.py` (striber). Skriver du `alle` i stedet for et felt, måler den alle felter, der mangler. Den kan stoppes og startes igen.

Åbn `data/raa/horsens/felter/stensballe_7_2_haekke.jpg`. De røde streger skal ligge oven på hækkene på fotoet. Lyserøde streger viser græs, som kortet ellers ville tegne som vej. Passer det ikke, så ret feltets fil, eller skriv en sag om det.

Røde streger i skov, siv og langs stranden gør ikke noget. `byg.py` springer dem over, når der hverken er et hus eller en vej i nærheden, eller når der er tæt med træer på begge sider.

Vejene skal du ikke gøre noget ved i det enkelte felt. `byg.py` gør dem flade på tværs og jævne på langs med `vejhoejde.py`. Kantsten, fortov og striber måles for hele området på én gang, og det har sin egen opskrift: **[VEJE.md](VEJE.md)**. Går en vej på en bro over en anden vej, bliver broen tegnet, når OpenStreetMap har den som bro.

### Farver, tage og solceller
Når alle felter i området er målt, måles resten for hele området på én gang:
```bash
python data/loev.py horsens stensballe                                    # træers og hækkes farve
python data/mure.py horsens stensballe alle --noegle ~/noegle.txt         # væggenes farve
python data/tagslags.py horsens stensballe alle --noegle ~/noegle.txt     # tegl, stål eller glat tag
python data/solceller.py horsens stensballe alle --noegle ~/noegle.txt    # solceller
python data/tegn.py horsens stensballe farver                             # jordens farver
python data/tegn.py horsens stensballe vejnet                             # kun vejene om igen (et halvt minut)
python data/tegn.py horsens stensballe belaegning                         # indkørsler og pladser om igen, når vejene er rettet
python data/asfalt.py horsens stensballe                                  # store flader med mørk asfalt
```
Farverne måles på fotoet og regnes om i `skaerm.py`, så skærmen viser den farve, fotoet har.

Grå belægning har én farve i kortet. En stor p-plads med asfalt er meget mørkere, så `asfalt.py` finder de grå flader over 150 kvadratmeter, der er mørke og blålige på fotoet, og giver dem deres egen farve. Små mørke flader tager den ikke med: tæt på huse er det mørke oftest skygge eller et tag, der hælder ind over fotoet. Scriptet skriver, hvilke felter pladserne ligger i. Mål striberne i de felter igen, så kommer p-pladsens båse med:
```bash
python data/maerker.py horsens stensballe 6_6 --noegle ~/noegle.txt
```

Solcellerne skal du se efter, for skygger, ovenlys og glastage ligner solceller:
```bash
python data/solceller.py horsens stensballe ark --noegle ~/noegle.txt
```
Åbn arkene `data/raa/horsens/solceller_stensballe_ark*.jpg`. Over hver rude står husets nummer og delen, fx `g1038009718.0`.
- **Gul firkant** tæller med. Er den ikke solceller, så skriv `"hus.del"` i `data/solceller/stensballe_nej.json`
- **Orange firkant** er reglen i tvivl om. Er den solceller, så skriv `"hus.del"` i `data/solceller/stensballe_ja.json`
- **Lyseblå firkant** er fundet på farven, og kun cirka hver tiende er solceller. Er den det, så kopiér delens linje fra `data/raa/horsens/solceller_stensballe_blaa_fund.json` over i `data/solceller/stensballe_blaa.json`

Kør til sidst `python data/solceller.py horsens stensballe afgoer`. Scriptet finder langt fra alle anlæg. Ser du et, det har overset, så skriv en sag om det.

## 4. Læs husene
Nu ligger der ét ark pr. hus i `data/raa/horsens/ark/stensballe_7_2/`. Det er her, din AI kommer i brug. Den skal kunne se billeder og skrive en fil. Giv den denne besked:

> Læs afsnittet "Sådan læses et ark" i data/OPSKRIFT.md. Læs derefter arkene i data/raa/horsens/ark/stensballe_7_2/, ét ad gangen, og skriv husene i data/detaljer/stensballe/7_2.json. Se hvert ark én gang. Zoom kun ind, hvis en væg ikke kan læses. Kør til sidst `python data/tjek.py stensballe 7_2`, og ret det, den finder.

Gode råd:
- Del feltet op med 10 huse ad gangen. Så glemmer AI'en ikke reglerne undervejs
- Arkene kan læses tre ad gangen. Det går hurtigere og giver samme resultat
- Skal mange huse læses, så lad flere læsere arbejde samtidig med hver sit hold. Giv hver læser sin egen arbejdsmappe, ellers overskriver de hinandens hjælpefiler
- Lad en gang imellem to læsere læse det samme hold, og sammenlign. I Stensballe var de enige om 19 af 20 åbninger, og åbningernes midte lå 5 centimeter fra hinanden. Farve og materiale er de mindre enige om, når væggen er lys: hvid puds og gule sten ligner hinanden fra luften
- Skal et helt område læses, så lad en hold-leder styre otte-ni læsere ad gangen: den giver hver læser et hold, ser efter med `tjek.py`, om holdet er i orden, og giver et hold, der blev afbrudt, én ny læser. Sådan blev hele Stensballe læst
- Bed læseren gemme efter hvert tredje hus. Falder netværket ud, er det læste ikke tabt: lav nye hold af de huse, der mangler, og fortsæt
- Åbninger smallere end 25 centimeter er læsefejl. `tjek.py` peger på dem: slet dem
- Skure, garager og carporte under 30 kvadratmeter kan vente. De tegnes uden vinduer
- Lad ikke AI'en se på andet end arkene. Den må ikke slå husene op på nettet

## 5. Prøv og ret
```bash
python data/tjek.py stensballe 7_2 ret
```
Scriptet finder vinduer uden for væggen, åbninger oven i hinanden, dele der mangler og hække gennem huse. `ret` sætter døre ned på jorden og giver muren den farve, der er målt på fotoet. Der skal stå **0 fejl**.

## 6. Byg og sammenlign
```bash
python data/byg.py horsens
```
Start siden som i [README.md](../README.md), og flyv hen til feltet. Sammenlign tre huse med deres ark:
- [ ] Vinduer og døre sidder på de rigtige vægge
- [ ] Tag og mur har den rigtige farve
- [ ] Solcellerne ligger på de tage, der har dem på fotoet
- [ ] Ingen hække går gennem huse, veje eller indkørsler
- [ ] Vejene samler sig i krydsene, og striberne ligger som på fotoet

## 7. Send feltet ind
Send en **Pull request** med feltets to filer. Sæt et billede af kortet før og efter ind, og skriv, hvilken AI du har brugt. Send ikke noget fra `data/raa/`. Skråfoto skal ikke med.

---

# Sådan læses et ark

Du får ét billede (et ark) for hvert hus og skriver, hvad der kan ses. Et script tegner huset ud fra det. Du skal kun læse af. Du skal ikke gætte og ikke pynte.

## Arket
- **Øverst**: huset ovenfra og fra fire sider. De gule tal er husets **dele**: hovedhus, fløj, garage. De røde streger er delenes vægge.
- **Gule overskrifter**: én væg ad gangen, set lige forfra udefra. `del 0 side 2` er væg nummer 2 på del 0. Tallene under billedet er **meter fra væggens venstre hjørne**. Tallene til venstre er **meter over jorden**. `bred` er det stykke, der kan ses. Begynder tallene ikke ved 0, er resten skjult bag en anden del. Brug tallene, som de står.
- **Blå overskrifter**: taget set ovenfra. Tallene er meter langs side 0 (vandret) og meter ind fra side 0 (lodret).

## Regler for højden
1. **Tagkanten skjuler toppen af væggen**, for fotoet er taget skråt ovenfra. Et vindue eller en dør, der går helt op til tagkanten, slutter ved **2,1**. Et vindue fra 0,9 og op til tagkanten er altså 1,2 højt. Kan du se overkanten af vinduet, så brug det, du ser.
2. **Døre begynder altid ved 0**, også når de ser ud til at svæve.
3. **Står hele væggens fod højere end 0 på skalaen**, fx ved 0,4, så træk det fra alle højder på den væg.

## Regler for det, du ser
4. En sort flade uden ramme er som regel skygge. Er den bred, helt mørk og går ned til jorden under et tag, er det en `aaben`: carport eller overdækket terrasse. Skriv kun `aaben`, når den er over 2 meter bred. En stolpe midt i giver to åbninger.
5. Ting foran væggen skal ikke med: træer, biler, havemøbler, parasoller, campingvogne.
6. Delene kan ligge oven i hinanden. Se efter på billedet ovenfra. Kan samme vindue, skorsten eller tagvindue ses på to dele, så skriv det kun på den del, hvor det hele er med.
7. Kan du ikke se en væg ordentligt, så skriv ikke noget om den. Det er bedre at mangle et vindue end at opfinde et.
8. **Murens farve** læses på en væg i sol. I skygge ser alt brunt ud. Er du i tvivl om rød eller brun mursten, så vælg `roed`.
9. En karnap er en `glasdoer`, hvis glasset går til jorden, og ellers et `vindue`. En dør, der er trukket ind i væggen, er en `doer`. Trekantet glas i gavlen og en altan, der er trukket ind i gavlen, skrives som et `vindue` i den bredde og højde, det fylder.
10. Er kun **trekanten øverst i gavlen** beklædt med brædder eller malet, så brug `gavl`. Er hele siden anderledes, så brug `sider`.
11. **Taget**: tagsten har tydelige rækker på begge ledder, og hver sten kan anes. Plader har kun striber den ene vej eller er helt glatte. Er du i tvivl, så vælg `tegl` på et skråt tag.
12. Flere ens, mørke felter i række på taget er solceller og skal ikke med. Et `ovenlys` har en lys ramme rundt om.
13. En pergola uden tag er ikke en bygning. Er den en del for sig selv, så skriv `udgaar`.
14. **Et tag på stolper** uden vægge skrives med `"stolper": true` på delen og uden åbninger: tankstation, cykelskur, halvtag og en carport, der er åben hele vejen rundt. Er der væg på en eller flere sider, så brug `aaben` på de åbne sider i stedet.
15. På en butik, hal eller lagerbygning er de fleste vægge lukkede. Skriv kun de vinduer, døre og porte, du kan se. Indgangen med glas er en `glasdoer`.

## Det skal du skrive
Én JSON-fil med husene. Alle mål er i meter med én decimal:
```json
{
 "g1038013963": {
  "ramme": "hvid",
  "dele": {
   "0": {
    "mur": "roed", "slags": "sten", "tag": "tegl",
    "aabninger": [
     [0, 0.7, 0.9, 1.4, 1.2, "vindue", 2, 1],
     [0, 9.9, 0.0, 1.0, 2.1, "doer"],
     [2, 10.2, 0.0, 2.9, 2.1, "glasdoer", 2, 1]
    ],
    "paa_taget": [["haette", 8.8, 2.9], ["ovenlys", 3.0, 2.0, 0.8, 1.2]]
   },
   "1": {"mur": "hvid", "slags": "trae", "tag": "pap", "aabninger": []}
  }
 }
}
```
- **Åbninger**: `[side, venstre kant, bund, bredde, højde, slags, felter vandret, felter lodret]`. De to sidste er, hvor mange ruder vinduet er delt i. Udelad dem, hvis det ikke kan ses. Er rammen en anden farve end på resten af huset, så skriv farven til sidst, fx `"sort"`
- **Slags åbning**: `vindue`, `doer` (tæt dør), `glasdoer` (glas til jorden), `port` (garageport), `aaben` (carport eller overdækning)
- **`mur`**: `roed`, `gul`, `brun`, `hvid`, `graa`, `sort`, `blaa` eller `groen`
- **`slags`** på muren: `sten` (mursten), `puds` (glat eller malet) eller `trae` (brædder)
- **`tag`**: `tegl` (bølgede tagsten), `plader`, `pap` (glat, næsten altid fladt), `staal`, `straa` eller `glas`
- **`paa_taget`**: `[slags, langs, ind]` for midten af tingen. Slags er `skorsten` (muret, kaster skygge), `haette` (lille rør eller udluftning), `ovenlys` (tagvindue, skriv også bredde og højde) eller `ventilation` (kasse med blæsere eller rør på et fladt tag, skriv også bredde og længde). Solceller er målt i forvejen
- **`gavl`**: `["hvid", "trae"]`, når trekanten øverst i gavlene er anderledes end muren
- **`sider`**: `{"2": ["hvid", "trae"]}`, når én side er anderledes end resten af delen
- **`ramme`**: vinduernes farve: `hvid`, `sort`, `graa`, `brun` eller `roed`. Skriv `hvid`, hvis der ingen vinduer er
- **`stolper`**: `true` på en del, der kun er et tag på stolper. Så er `mur` farven på stolper og tagkant
- **`udgaar`**: `true` på en del, der slet ikke er en bygning, fx en smal rest langs en væg

Alle dele skal med, også dem uden åbninger.

## Det må du ikke
Skriv kun om bygningerne. Skriv aldrig om personer, nummerplader, kameraer, alarmer eller andet, der fortæller noget om dem, der bor der. Se aldrig efter i Google Maps, Street View eller Krak.
