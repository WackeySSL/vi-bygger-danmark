# Opskriften: sådan bygger du et område

Her står, hvordan et område går fra tomt kort til huse med de rigtige tage, vinduer, døre, hække og veje. Du kan gøre det selv eller sammen med den AI, du plejer at bruge. Alt kommer fra offentlige danske data.

Området er delt i **felter på 250 gange 250 meter**. Ét felt er én opgave. Hvert felt har sine egne to filer, så mange kan bygge på samme tid uden at komme i vejen for hinanden:

| Fil | Indhold | Hvem laver den |
|---|---|---|
| `data/felter/<område>/<felt>.json` | hække, buske, træer, striber og det rigtige forløb af vejens kant | scripts |
| `data/detaljer/<område>/<felt>.json` | vinduer, døre, porte, mur og tag på hvert hus | dig eller din AI |
| `data/smaating/<område>/<felt>.json` | havemøbler, legeredskaber, bænke og andre små ting | dig eller din AI |
| `data/facader/<område>.json` | facader, der står inde under et stort tag: dybde, søjler og felter | `facader.py`, set efter af dig eller din AI |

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

## 4b. Facader under et stort tag

Arket retter væggen op, som om den stod helt ude ved tagkanten. Det passer på de fleste huse. På skoler, institutioner og butikker står facaden tit et par meter inde under taget, og så viser arket søjler og jord i stedet for væggen. Dem finder `facader.py`:

```bash
python data/facader.py horsens stensballe g1038014956 --noegle ~/noegle.txt     # husnumre eller felter: laver forslag og ark
python data/facader.py horsens stensballe brug g1038014956_0_2                  # hus_del_side: læg den gode facade ind i kortet
```

1. Scriptet retter væggen op på 3-5 skråfotos, hver gang 20 cm længere inde. Dér, hvor fotoene viser det samme, står væggen.
2. Skyggen fra taget regnes ud fra solens stand på fotoets klokkeslæt og lysnes. Ellers ligner den mørkt glas.
3. Søjler findes som smalle, lyse streger ude ved tagkanten. Facaden deles i felter med hver sin farve, og mørke felter bliver til ruder.
4. Tage, buske og huse foran sorteres fra: taget kendes på farven og omridset, buske på, at de er grønne.
5. **Selvtjek:** ét foto bliver gemt og ikke læst. Bagefter skal scriptet gætte, hvordan væggen ser ud på netop det foto. En facade består kun, når gættet ligner fotoet (mindst 0,5 af 1), ligner klart bedre end det gamle hus, og der er søjler eller en skygge, der passer med solen. Ellers skal dybden selv vise, at den er rigtig.

Scriptet skriver JA eller nej ud for hver facade, og hvorfor de andre vægge blev sprunget over.

**Se alligevel hvert JA efter.** Arkene ligger i `data/raa/<by>/facader/`: facaden i den fundne dybde, skyggen lysnet, fotoet fra selvtjekket, det gamle hus, scriptets gæt og felterne. Tag kun facaden med, når gættet og fotoet viser det samme. En altan eller en udvendig trappe kan bestå prøven uden at være en væg: den skal du lade være. Døre og vinduer skriver du stadig i `detaljer`. De flytter selv med ind på facaden.

Byg kortet, og sammenlign huset før og efter med fotoet. Ligner det ikke bedre, så tag facaden ud igen: slet huset i `data/facader/<område>.json`. I Stensballe bestod 23 af 195 forslag på de store bygninger selvtjekket, men kun 3 gjorde kortet bedre.

## 4c. Tagets form: skæve tagrygge, skrå gavle og kviste
Kør trinene i denne rækkefølge, når husene er målt og læst. Alle tal findes på fotoene ovenfra.
1. `python data/tagryg.py <by> <område> --noegle <fil>` retter tage, der er målt som to smalle tage, men er ét med skæv tagryg. Det sker især på rækkehuse med mange kviste.
2. `python data/valme.py <by> <område> --noegle <fil>` finder gavle, der er skåret af. En skrå ende har sin egen ensartede farve på fotoet, og den trekant leder scriptet efter. Resultatet ligger i `data/valme/<område>.json`. Ser en skrå gavl forkert ud i kortet, så slet den dér.
3. `python data/kviste.py <by> <område> find --noegle <fil>` laver ark med de tage, der kan have kviste. Læs dem, og skriv kvistene i `data/kviste/<område>_laest.json`. Hver kvist er `[x0,x1,y0,y1]` i meter, som tallene på arket står. Et vindue, der ligger fladt i taget, er ikke en kvist. Det er et andet af husets tage, der krydser ind, heller ikke.
4. `python data/kviste.py <by> <område> maal --noegle <fil>` måler højden og lægger kvistene i `data/kviste/<område>.json`.

## 4c2. Tagets farver
`python data/tagfarver.py <by> <område> --noegle <fil>` måler farven på de tage, der har fået den fælles gråbrune farve, fordi de ikke kunne måles, og retter de farver, der er tydeligt forkerte. Den finder også de hætter, der er lyse. Kør den, når husene er læst.

**Røde tage får et løft.** Skråfotos farver har et gråt slør. Kortets græs er gjort friskere end fotoets, så et rødt tag i fotoets rå farve ser udvasket ud ved siden af. `tegl()` i `data/detaljer.py` gør derfor tage, der er læst som `tegl` og målt rødlige, stærkere i farven og holder dem røde. Løftet vokser jævnt fra brune til røde tage, så to ens nabotage ikke ender forskelligt, og fløje på samme hus med næsten samme tegl får én farve. Grå tage røres ikke. Skriv altid `tag` rigtigt i læsningen, for ellers virker det ikke. Røde murstensmure (`mur` er `roed` og `slags` er `sten`) får det samme løft af `mursten()`, også når de er målt næsten grå.

`python data/tagfelter.py <by> <område> --noegle <fil>` deler store flade tage i felter med hver sin farve, fx når halvdelen har fået nyt tagpap.

## 4d. Åbne carporte og halvtage
`python data/carporte.py <by> <område> ark --noegle <fil>` laver ark med de små bygninger, der ikke er læst endnu. Skriv i `data/carporte/<område>.json`, hvilke sider man kan se ind under taget fra, og væggens farve: `{"g1038009345_0":["0","brun"]}`. Brug `"alle"`, når taget står på stolper hele vejen rundt, `""`, når der er vægge på alle sider, og `"x"`, når det ikke er en lille bygning. En side i skygge er ikke i sig selv åben: se efter væggens fod. I Stensballe blev 48 af 57 kendte bygninger læst rigtigt som åbne eller lukkede.

## 4e. Åbne hjørner og overdækkede indgange på større bygninger
`python data/udhaeng.py <by> <område> --noegle <fil>` leder efter steder, hvor væggen mangler, og man kan gå ind under taget. Det lægger fotoene ned på gulvet bag væggen: er de enige om gulvet, men ikke om væggen, er der nok åbent. Linjerne "åbent hjørne" er steder, hvor to vægge, der mødes, begge ser åbne ud. Se dem først.

Fundene er forslag, ikke svar. I Stensballe gav 175 store bygninger ni hjørner, og kun tre af dem så rigtige ud på fotoet. Se arkene i `data/raa/<by>/udhaeng/`, og skriv de rigtige i `data/udhaeng/<område>.json`: `{"g1038010184_0":[[39.5,42.8,0,2.6,3.15]]}`. Tallene er fra og til langs side 0, fra og til ind over huset, og højden op til underkanten af taget, alt i meter. Det virker kun på dele med fire hjørner. Et mørkt felt under en lys kant ved et hjørne er tit en åbning og ikke et vindue: se efter, om gulvet udenfor fortsætter ind under taget.

## 4f. Lad scriptet læse husene først
Det gælder både små huse og store bygninger. Scriptet laver en kladde, og du retter den:

1. `python data/laes.py <by> <område> <huse> --noegle <fil>` finder vinduer og døre på skråfotoet og tegner dem på billeder i `data/raa/<by>/laes/`. Lyseblå er vinduer, gul er glasdøre, lilla er døre. Det sorte billede under viser, hvor scriptet tror, der er en åbning: jo lysere, jo mere sikkert. Det tager cirka 2 sekunder pr. hus, når fotoene er hentet.
2. Se hvert billede igennem. Ret det, der er forkert.
3. `python data/laes.py <by> <område> kladde <fil.json> <huse>` skriver fundene som en læsning. Murens farve, materialet og taget står som `?`, for dem kan scriptet ikke se. Læs dem på arket.
4. Gem den i `data/detaljer/<område>/`, og kør `data/tjek.py`.

Målt på 27 store bygninger, som scriptet ikke har lært af: det finder 66 % af åbningerne, og 84 % af det, det finder, er rigtigt. Målt på 200 små huse, det aldrig har set: 72 % og 73 %. Det er målt mod huse, der er læst med øjet, og den læsning har også fejl: af 40 tilfældige "forkerte" fund på små huse var omkring 15 rigtige vinduer og døre, der manglede i læsningen. På rene facader i sol finder det næsten alt. Det tager typisk fejl her:
- baldakiner over indgange, trin, bede og havemøbler bliver til vinduer
- svalegange og trappetårne foran væggen
- hvide vinduer på en lys væg og vægge, der kun ses på to fotos
- naboens tag eller en lys plads, der står foran væggen

Murens farve måles i forvejen af `mure.py`. Er en mur læst som rød, gul eller brun, men målt næsten grå eller helt hvid, er den målt i skygge, på en svalegang eller på vinduerne. Så giver `byg.py` den farve fra en anden del af huset eller fra områdets andre mure. Derfor er det vigtigt, at farveordet er læst rigtigt.

Har byggeriet en rytme, så skriv den i stedet for at rette vindue for vindue: samme vindue i de samme afstande på hver etage.

Se derfor hvert hus efter på billedet, tilføj det manglende, og slet det forkerte. På små huse er de typiske fejl desuden biler og døråbninger i et udhus, et vindue, der er trukket ned til jorden, og vinduer bag træer.

Modellen ligger i `data/laes_model.json`. `data/laes_laer.py` laver den om i tre trin. Kommandoerne står øverst i filen. Gem altid nogle huse, den ikke lærer af, og mål på dem. Brug nye huse til den sidste måling. Behold kun en ændring, hvis tallet bliver bedre.

### Ret vægge, der er læst skævt
Et skråfoto ligger typisk 15 cm forkert og nogle gange over en halv meter. Er huset læst på det ene foto, sidder alle vinduer på væggen lige så skævt. Det retter scriptet bagefter:

1. `python data/ret_vaegge.py <by> <område> find --noegle <fil>` lægger alle fotos af en væg oven i hinanden og finder midten. Det kræver mindst tre fotos. Regn med cirka et sekund pr. hus.
2. `python data/ret_vaegge.py <by> <område> skriv` flytter vinduer og døre på de vægge, der er mindst 25 cm skæve. Hele væggen flyttes samlet, og døre bliver på jorden. Ligger hele huset forskudt på fotoene, trækkes det fra, så vinduerne passer til husets hjørner. Kan scriptet ikke se begge hjørner, flytter det ikke væggen til siden.
3. Kør `data/tjek.py`.

Scriptet flytter kun en væg, når det er sikkert. Vægge med altaner eller svalegange flytter det ikke. I Stensballe så det på 9.626 vægge og flyttede 430. Se et tilfældigt udsnit efter på fotos, før du stoler på det i et nyt område.

## 4g. Svalegange

På en bygning med svalegang går statens omrids tit helt ud til gangens forkant. Så ender taget 1,5-2 meter for langt ude, og muren med dørene mangler. Du ser det på, at tagkanten på fotoet lige ovenfra ligger inden for omridset.

1. Mål, hvor langt muren skal rykkes ind, på fotoet lige ovenfra.
2. `python data/svalegang.py <område> <fil i detaljer> <hus> <del> <side> <dybde> <gulv> [<gulv> ...]` rykker muren ind, flytter åbningerne på nabovæggene med og skriver gangene. `--raek <fra> <til>` er det stykke, der har rækværk. Uden for det støder gangen op til en anden gang. **Kør den kun én gang pr. side**, for hver kørsel rykker muren igen.
3. Passer omridset allerede med tagkanten, så skriv kun gangen under `foran`.
4. `python data/fold.py <by> <område> <hus> <del>:<side> --noegle <fil>` viser væggen lige forfra med mål i meter. Læs døre og vinduer på den øverste etage.
5. De nederste etager er skjult bag gangene. Boligerne gentager sig næsten altid med samme afstand og med dørene over hinanden, så gentag den øverste etage nedad. Se efter, om du kan skimte en dør eller to dernede, der passer.

En gård mellem høje fløje ligger i skygge på luftfotoet, og belægningen bliver tit til græs. Den rettes med `belaegning` i `data/veje/<område>_ret.json`, se VEJE.md.

## 4h. Små ting: havemøbler, legepladser og bænke
Borde med stole, trampoliner, drivhuse, gynger, mål, flagstænger, bænke og broer. Pladsen læses på fotoet lige ovenfra, og siden tegner hver ting som en enkel figur i den rigtige størrelse.

1. Lav arkene. Scriptet springer de steder over, hvor der hverken er huse, stier eller baner:
```bash
python data/smaating.py horsens stensballe ark --noegle ~/noegle.txt        # eller kun nogle felter: ark 7_2 7_3
```
2. Lad din AI læse dem. Giv den denne besked:

> Læs afsnittet "Små ting: sådan læses et ark" i data/OPSKRIFT.md. Læs derefter arkene data/raa/horsens/smaating/ark/stensballe_7_2_*.jpg, fire ad gangen, og skriv tingene i data/smaating/stensballe/7_2.json. Gå hver have og hver terrasse igennem. Se hvert ark én gang.

3. Sæt tingene på kortet. Det skal bygges først, for scriptet tjekker mod det, siden tegner:
```bash
python data/byg.py horsens
python data/smaating.py horsens stensballe placer --noegle ~/noegle.txt     # skriver side/horsens-smaating.json
python data/byg.py horsens                                                  # fjerner buske, der viste sig at være en trampolin, og gør drivhuse til glas
```
4. Se en tilfældig stikprøve efter. Arkene viser hver ting ovenfra, med omridset på, og fra to sider. Tæl, hvor mange der er rigtige:
```bash
python data/smaating.py horsens stensballe stikproeve 60 --noegle ~/noegle.txt
```

`placer` gør det her:
- lægger OpenStreetMaps bænke, borde, skraldespande, legeredskaber og broer til, når de ikke er læst på fotoet. De vendes mod den nærmeste sti
- drejer ting, der næsten står lige med husets væg, så de gør det helt, og vender bænke mod stien, sofaer væk fra væggen og mål mod banen
- flytter ting op til 1,6 meter, når de rører et hus, en hæk, en vej, et fortov eller en sti. Kan de ikke stå der, kommer de ikke med. Det sker mest under halvtage
- fjerner det, der er læst to gange, og det, der har en umulig størrelse
- måler farven på borde, parasoller, sofaer og trampolinens kant på fotoet
- finder de drivhuse, statens kort har som bygninger, og skriver dem i `data/smaating/<område>_drivhuse.json`, så de bliver tegnet i glas

**Målt i Stensballe:** 112 felter og 1246 ark gav 3577 ting på siden: 888 havemøbelsæt, 549 højbede, 450 trampoliner, 353 liggestole, 231 drivhuse, 172 loungesofaer, 147 mål, 127 borde med faste bænke, 120 bænke, 91 parasoller, 81 flagstænger, 161 legeredskaber og 63 pavilloner. Resten er blandt andet tørrestativer, bålsteder, bassiner og badebroer.

- I en tilfældig stikprøve på 72 var 65 rigtige. Ved de sidste 7 stod der også noget, men det var en anden slags ting (4) eller til at tvivle på (3). Parasoller og bænke var de svageste. Derfor blev alle 268 af dem set igennem bagefter, og cirka 60 blev rettet. Gør det samme i et nyt område.
- Stikprøven siger ikke, hvor meget der mangler. Ting under træer og halvtage kan ikke ses på fotoet. Fem bænke fra OpenStreetMap kunne heller ikke findes på fotoet, men er med.
- Et script, der selv ledte efter ting ud fra højden, var ikke nok: i fire felter fandt det 1294 steder, og kun 6 % af dem var en ting.
- OpenStreetMap kender kun cirka 60 af tingene, og statens kort har kun en del af drivhusene.
- Siden tegner kun de nærmeste ting. Et billede tog 11,2 millisekunder mod 10,9 uden tingene i en computers størrelse, og 8,4 mod 8,5 i en telefons størrelse. Forskellen er mindre end usikkerheden. Begge er målt på en computer.
- At læse fire til otte felter (cirka 70 ark) bruger omkring 220.000 tokens.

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
2. **Døre begynder altid ved 0**, også når de ser ud til at svæve. Det gælder ikke altandøre oppe på en etage.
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
- **`paa_taget`**: `[slags, langs, ind]` for midten af tingen. Slags er `skorsten` (muret, kaster skygge), `haette` (lille rør eller udluftning), `ovenlys` (tagvindue, skriv også bredde og højde) `ventilation` (kasse eller rør på et fladt tag, skriv også bredde og længde), `koeler` (lys kasse med runde blæsere på toppen, skriv kassens bredde og længde; blæserne tegnes selv) eller `raekvaerk` (rækværk om et anlæg, skriv bredde og længde). Solceller er målt i forvejen
- **`foran`**: altaner og baldakiner foran væggen: `[side, venstre kant, bund, bredde, højde, dybde, "altan", "baldakin", "svalegang" eller "glastag", farve]`. Et glastag er et fladt tag af glas, man kan se igennem; farven er sprossernes. Bunden på en svalegang er gulvets overside, og højden er rækværkets (0,05 betyder uden rækværk). Søjlerne kommer af sig selv. Højden på en altan er brystningens. Døren bag altanen skrives som en `glasdoer`, der begynder ved altanens gulv
- **`gavl`**: `["hvid", "trae"]`, når trekanten øverst i gavlene er anderledes end muren
- **`sider`**: `{"2": ["hvid", "trae"]}`, når én side er anderledes end resten af delen
- **`ramme`**: vinduernes farve: `hvid`, `sort`, `graa`, `brun` eller `roed`. Skriv `hvid`, hvis der ingen vinduer er
- **`stolper`**: `true` på en del, der kun er et tag på stolper. Så er `mur` farven på stolper og tagkant
- **`udgaar`**: `true` på en del, der slet ikke er en bygning, fx en smal rest langs en væg

Alle dele skal med, også dem uden åbninger.

## Det må du ikke
Skriv kun om bygningerne. Skriv aldrig om personer, nummerplader, kameraer, alarmer eller andet, der fortæller noget om dem, der bor der. Se aldrig efter i Google Maps, Street View eller Krak.

---

# Små ting: sådan læses et ark

Et ark viser 62,5 gange 62,5 meter lige ovenfra. Øverst er nord. Inden for den gule ramme er de gule tal meter fra rammens **venstre** kant (x) og **nederste** kant (y). Der er et lille kryds for hver 10 meter og en prik for hver 5.

Skriv de ting, du **tydeligt** kan se og kende. Er du i tvivl om, hvad det er, så lad det være. Det er bedre at mangle et bord end at opfinde et. Skriv kun ting, der har deres midte inden for den gule ramme.

Hver ting er `[slags, x1, y1, x2, y2, bredde]`, alt i meter med én decimal. De to punkter er enderne af tingens lange midterlinje, og bredden er målt på tværs. Er tingen rund, er de to punkter hver sin side af den, og bredden er den samme som afstanden. Læs enderne nøjagtigt af mod krydsene. Det er dem, der bestemmer plads, størrelse og drejning.

| Slags | Hvad | Sådan kendes den ovenfra |
|---|---|---|
| `havebord` | Bord med stole | En lys eller mørk plade på 1-3 m med små firkanter langs siderne. Mål kun pladen. Skriv antallet af stole til sidst |
| `sofa` | Lounge- eller hjørnesofa | En bred, blød form, tit L-formet, på en terrasse |
| `liggestol` | Solseng eller liggestol | Smal, cirka 0,7 gange 1,9 m. Skriv hver for sig |
| `parasol` | Parasol | Rund eller ottekantet dug på 2-4 m med folder mod midten |
| `pavillon` | Havepavillon, havetelt eller stofsejl | Firkantet eller ottekantet tag på 3-4 m på stolper, også med glas. Den er tit tegnet som en parasol: pavillonen har hjørnestolper og tit gulv og rækværk |
| `trampolin` | Trampolin | Mørk, rund eller oval flade på 2,5-5 m med en tydelig kant |
| `gynge` | Gyngestativ | En tynd bom med skrå ben og tit en skygge. Enderne er bommens ender |
| `rutsjebane` | Rutsjebane | Et smalt, glat bånd. Første punkt er toppen |
| `klatrestativ` | Klatrestativ eller legetårn | Platforme, stolper og net i en klynge |
| `legehus` | Legehus | Meget lille hus under 6 m² |
| `sandkasse` | Sandkasse | Lys, glat firkant eller cirkel med kant |
| `vippe`, `karrusel` | Legeredskaber | Kun på legepladser |
| `drivhus` | Drivhus | Glas med sprosser i et net, 2-5 m |
| `pool` | Svømmebassin, også små runde | Blåt eller grønt vand med kant |
| `spabad` | Spabad | Firkantet eller rundt, cirka 2 m, med eller uden låg |
| `hoejbed` | Højbede og køkkenhavens kasser | Rette kasser med jord eller planter. Skriv højst 8 pr. have |
| `braende` | Brændestabel | Lang, smal og med småt mønster i enden, langs en væg eller et hegn |
| `baalsted` | Bålsted | Rund ring på 1-2 m med mørk midte |
| `toerrestativ` | Tørrestativ | Tynde snore i en firkant eller en paraply |
| `maal` | Fodboldmål | Hvid ramme med net. Enderne er de to stolper, bredden er dybden |
| `basket` | Basketkurv | Stander med plade |
| `baenk` | Bænk | Smal, cirka 0,5 gange 1,8 m, ved en sti, en plads eller i en have |
| `bordbaenk` | Bord og bænke i ét | Tre parallelle streger, cirka 1,8 gange 1,6 m |
| `cykelstativ` | Cykelstativ | En række bøjler eller en tæt række cykler |
| `flagstang` | Flagstang | En lang, tynd, hvid streg og en lang, tynd skygge, der mødes ved foden. Skriv foden som begge punkter og bredden 0,1 |
| `badebro` | Lille bro ud i vandet | Smalt dæk fra bredden ud i vandet |

**Skriv ikke**: biler, trailere, campingvogne, både, grill, krukker, affaldsspande, skure, carporte, faste overdækninger, trapper, hække, buske, lygter og brønddæksler. Skriv aldrig om personer, kameraer, alarmer eller andet, der fortæller noget om dem, der bor der. Tagets ovenlys, skorstene og solceller er ikke små ting.

Se hver terrasse efter for sig: det er dér, borde, sofaer og liggestole bliver overset. Typiske fejl: paller og byggematerialer er ikke borde. En sort, rund plet uden kant er skyggen af en busk. En rund busk er ikke en trampolin. En terrasse af brædder er ikke en `pavillon`, og et felt med fliser er ikke et `hoejbed`. Et rundt bord er under 1,8 m, har stole helt op til kanten og en kort skygge. En parasol er større, og skyggen ligger et stykke væk. Er der en plade mellem to bænke, er det én `bordbaenk` og ikke en `baenk`. En lys firkant kan være en flise eller et dæksel: et bord kaster en skygge mod nord-nordøst.

Skriv én fil pr. felt med alle feltets ark, også dem uden noget:
```json
{
 "00": [],
 "13": [["havebord",41.2,8.3,43.1,9.0,0.9,6],["trampolin",12.0,50.5,15.6,50.5,3.6]]
}
```
