# Opskriften for veje

Her står, hvordan en vej bliver tegnet på kortet: lige kanter, kantsten, fortov i sin egen belægning og striber, der følger vejreglerne. Opskriften er skrevet, så du eller din AI kan gøre det samme i et nyt område og bygge videre på det, der mangler.

Den korte udgave:

1. **Statens kort bestemmer, hvor kanten ligger.** Vi tegner ikke kanter af efter fotoet.
2. **Luftfotoet bestemmer, hvad der er.** Er der maling på asfalten? Er fortovet lyst eller mørkt?
3. **Vejreglerne bestemmer formen.** I byen er en midterlinje 10 cm bred med 2,5 m streg og 5 m mellemrum. Det ved vi, så det tegner vi, i stedet for at tegne en udtværet plet af efter fotoet.
4. **Det, vi ikke kan genkende, tegnes, som det er målt.** Pile, cykelsymboler og spærreflader bliver stående som pletter. Biler, tagkanter og solpletter sorteres fra.
5. **Læg altid resultatet oven på fotoet, før du tror på det.** Det har fundet fejl hos os hver gang, også nogle, som ingen tal havde vist.
6. **En vej og et fortov holder ikke op midt i det hele.** Ser noget mærkeligt ud, så se først efter på skråfotos fra siden. Kan de heller ikke give svaret, så se længere frem fra begge sider. Er det ens på begge sider, så fortsætter det imellem, og det skal samle sig pænt.
7. **Mål, før du retter i en regel.** Se på ét foto ad gangen og på lysets tal. Afsnittet "Det lærte vi" viser hvorfor.

## Hvad vi bygger på

| Kilde | Hvad vi bruger den til | Vilkår |
|---|---|---|
| **GeoDanmark** (statens kort), via Dataforsyningen | Kørebanens kant, heller, foden af bump, riste ved kantstenen og master | CC BY 4.0. Nævnes som "@geodanmark" |
| **Skråfoto** (statens luftfotos). Vi bruger de lodrette billeder | Fortovets slags (billederne lagt sammen til ét luftfoto, 20 cm pr. punkt) og striberne (8 cm pr. punkt) | CC BY 4.0. Nævnes som "Skråfoto 2025, DMI, Kort og Grunddata". Billederne lægges ikke i projektet |
| **OpenStreetMap** | Vejens midterlinje, navn og klasse | ODbL |
| **Vejreglerne** på retsinformation.dk | Stribernes mål og mønstre | Lovtekst, fri at bruge |
| **Mapillary** (gadefotos) | Opslag, når luftfotoet ikke kan afgøre noget. Højst 5-10 fotos pr. vej | CC BY-SA 4.0. Fotos lægges ikke i projektet. Se [OPSKRIFT.md](OPSKRIFT.md) |
| Google Maps, Street View, Google Earth, Krak | **Må ikke bruges**, heller ikke som opslag | |

Vejreglerne er to bekendtgørelser fra 13. april 2023:
- [Nr. 425 om vejafmærkning](https://www.retsinformation.dk/eli/lta/2023/425): hvad hver stribe hedder og betyder (Q 41 til T 33).
- [Nr. 426 om anvendelse af vejafmærkning](https://www.retsinformation.dk/eli/lta/2023/426): hvor striberne bruges, og i bilag 5 deres mål.

Målene i denne opskrift er læst i bilag 5, som er billeder af tabeller. Er du i tvivl om et mål, så slå det op dér.

Mapillary dækker kun lidt. I Stensballe er der kun fotos fra hovedvejen, taget i sne i 2018. De viste striberne, men ikke fortovets belægning.

## Sådan gør du

Området skal være hentet og målt først, som der står i [OPSKRIFT.md](OPSKRIFT.md), trin 2 og 3. Vejene bruger luftfotoet (`orto.py`), statens kortfil (`bygninger.py`), jordens flader (`tegn.py`) og de hvide pletter i alle felter (`felt.py <by> <område> alle`). Så:

```bash
python data/vejting.py horsens stensballe                          # heller, riste, bump og fortovets slags, cirka et minut
python data/striber.py horsens stensballe --noegle ~/noegle.txt    # striberne, cirka 5-10 minutter første gang
python data/vejskraa.py horsens stensballe --noegle ~/noegle.txt   # ser efter fra siden, hvor de andre er i tvivl, cirka 6-10 minutter
python data/kantmaal.py horsens stensballe                         # kantstenenes højde, et par sekunder. Første gang hentes cirka 50 MB
python data/pbaase.py horsens stensballe --noegle ~/noegle.txt     # p-båsene, cirka 30 minutter
python data/broer.py horsens stensballe                            # broerne, et par sekunder
python data/vejudstyr.py horsens stensballe                        # gadelygter og vejskilte, et par sekunder
python data/byg.py horsens                                         # bygger kortet
python data/vejtjek.py horsens stensballe 4397 1143 --noegle ~/noegle.txt   # lægger resultatet oven på fotoet
```

| Script | Læser | Skriver |
|---|---|---|
| `vejting.py` | statens kort og luftfotoet | `data/veje/<område>_ting.json` |
| `striber.py` | de lodrette fotos og de hvide pletter fra `maerker.py` | `data/veje/<område>_striber.json` |
| `vejskraa.py` | fotos oppefra og fra fire sider, `_ting.json` og de hvide pletter | `data/veje/<område>_skraa.json` |
| `kantmaal.py` | Danmarks Højdemodel, ét punkt for hver 40 cm | `data/veje/<område>_kant.json` |
| `pbaase.py` | de lodrette fotos og pladserne fra OpenStreetMap | `data/veje/<område>_pbaase.json` |
| `broer.py` | OpenStreetMap og broernes kanter i statens kort | `data/veje/<område>_broer.json` |
| `vejudstyr.py` | masterne i statens kort, OpenStreetMap og striberne | `data/veje/<område>_udstyr.json` |
| dig | det, du kan se er forkert | `data/veje/<område>_ret.json` |
| `byg.py` med `vejflader.py` | alle filerne | `side/<by>.json` |
| `vejtjek.py` | de tre filer og fotoet | et billede med det tegnede oven på fotoet |
| `vejlup.py` | fotoet og de rå målinger | ét sted set helt tæt på |

`striber.py` gemmer sine rå målinger i `data/raa/<by>/striber_<område>.json`. Retter du kun i reglerne, kan du sie de gemte målinger igen på få sekunder med `--kun-regler`. Skriver du et eller flere vejnumre fra OpenStreetMap til sidst, prøves kun de veje, og intet gemmes. Med `--gem` måles de veje om og lægges ind mellem de gemte målinger.

Er selve kørebanen tegnet forkert, så ret reglerne i `vejnet()` i `tegn.py` og kør `python data/tegn.py horsens stensballe vejnet`. Det tager et halvt minut og rører ikke hække, træer og haver. Kør derefter scripterne her igen.

## Sådan tegnes vejen

### Flad og lige
- Vejen er flad på tværs og jævn på langs. Det gør `vejhoejde.py`, og det er ikke ændret her.
- Kørebanens kant er statens linje. Opmålingen har små knæk og slinger på under 15 cm. Dem retter `lige()` ud, så en lige vej får en lige kant. Rigtige hjørner og sving bliver stående.
- Kørebanen bestemmer. Det, den giver fra sig, når kanten rettes ud, går til fortovet ved siden af.
- Heller skæres ud af asfalten og hæves.

### Kørebane, cykelsti eller fortov?
Statens vejkanter deler området i flader, men kortet siger ikke, hvad hver flade er. Det afgør `vejnet()` i `tegn.py`:

| Fladen | Bliver til |
|---|---|
| Vejens midterlinje går gennem den på langs, der er vejkant rundt om, og den er befæstet på fotoet | kørebane. Også når vejen er meget bredere, end OpenStreetMap siger, eller midterlinjen ligger skævt |
| En smal stribe (under 4,2 m) med vejkant på begge sider og ingen midterlinje | fortov eller cykelsti langs vejen, aldrig kørebane |
| Et langt bånd med vejkant på kun den ene side | fortov med én bredde hele vejen: så langt ud fra kanten, som fotoet viser belægning, højst 4 m. Resten er rabat |
| En kort, bred og befæstet flade med vejkant | parkering |
| Den er grøn på fotoet | ikke belægning |

Veje, som OpenStreetMap har, men som mangler i vejfilen, hentes ind af sig selv, også dem, der kun er delvist inde i området.

### Kantsten
Der er kantsten dér, hvor kørebanen støder op til et fortov, og rundt om heller.

| Mål | Værdi |
|---|---|
| Bredde | 13 cm |
| Højde over kørebanen | den målte, mellem 6 og 12 cm. 10 cm, hvor den ikke er målt |
| Højde ud for en indkørsel | 3 cm |

Kørebane og fortov rettes ud hver for sig og kan ende nogle centimeter fra hinanden. Sprækker under 30 cm lukkes, ellers mangler kantstenen dér.

**Højden måles.** `kantmaal.py` ser i Danmarks Højdemodel, hvor meget jorden springer op lige uden for kørebanens kant. Ved fortove i Stensballe er det typisk 8 cm. Midt ude på kørebanen giver samme måling over 4 cm højst 2 % af stederne. Er springet under 3,5 cm på mindst 2 m, er kantstenen sænket. Målingen kan ikke sige, om der ligger fortov eller græs bag kantstenen: en græsrabat har også kantsten.

Hvor højden ikke er målt, gættes der: en indkørsel er et sted, hvor der ligger belægning (fliser, sten) lige bag fortovet. Ligger asfalten helt ud til græs eller hæk uden fortov, tegnes ingen kantsten. Statens kort lægger kørebanens kant dér, hvor kantstenen er, så en vej uden fortov i kortet har som regel heller ingen kantsten i virkeligheden.

### Fortov
For hver 6 meter langs kantstenen måles fortovets farve på luftfotoet og sammenlignes med kørebanen lige ved siden af:

| Slags | Regel | Tegnes som |
|---|---|---|
| `f` fliser | fortovet er mindst 3 gråtoner lysere end kørebanen | kantsten, en smal række brosten, en eller to rækker fliser (62,5 × 80 cm) med brosten imellem, og brosten ind til skellet |
| `a` asfalt | samme farve som kørebanen eller mørkere | jævn asfalt, hævet bag kantstenen |
| `g` græs | over halvdelen er planter | en rabat. Ingen kantsten, intet fortov |
| `?` skjult | skygge eller træer dækker | som det nærmeste punkt, der kunne måles |

Hvide striber på kørebanen tælles ikke med i kørebanens farve. Lysheden svinger fra punkt til punkt, så hvert punkt får midterværdien af punkterne 30 m til hver side på samme kantsten. Stykker under 8 m får samme slags som naboerne. Det samme gør stykker op til 25 m, når fortovet er ens på begge sider.

**Det her er et skøn.** Målingerne falder ikke i to tydelige grupper. På en vej med lys, gammel asfalt er forskellen mellem fliser og asfalt kun få gråtoner. Ved du, hvad der ligger, så skriv det i rettelserne.

**Huller lukkes.** Et fortov får aldrig et hul med græs midt i det hele og fortsætter på den anden side. Hullet er næsten altid en trækrone eller en hæk, der skjuler fortovet på fotoet, eller et stykke, der mangler i statens kort. `luk_huller()` går langs kørebanens kant og ser 10 m frem på begge sider af hullet (3 m, når hullet er højst 12 m langt):

- Ligger der fortov på begge sider, og er hullet højst 75 m, fortsætter fortovet igennem med samme bredde og samme slags.
- Munder en sti eller en grusvej ud i hullet, bliver det stående.
- Huse skæres fra.
- Viser skråfotos belægning i hullet, må det være op til 150 m. Viser de græs hele vejen, og er hullet over 12 m, er det rigtigt græs og bliver stående.

Det samme gælder slagsen: et stykke målt som græs mellem to stykker fortov får naboens slags. I Stensballe blev 116 steder lukket, 777 m i alt.

Fortovet hælder fra kantstenens top (10 cm) ned til 3,5 cm ved skellet, så det møder haven uden en kant.

### Når fotoet oppefra er i tvivl: se fra siden
`vejskraa.py` tager op til 11 fotos af hvert tvivlssted, tre oppefra og to fra hver af de fire sider, og lægger dem fladt ned på jorden. Det, der ligger på jorden, lander samme sted på alle fotos. Det, der rager op, flytter sig: trækroner, biler og tage.

- **Fortov eller græs?** Mindst to fotos skal vise en jævn belægning på fortovets plads. Så er det fortov, også selv om et træ skjuler det på de andre. Viser tre ud af fire fotos grønt, og viser ingen belægning, er det græs. Ellers er svaret "ved ikke", og så fortsætter det fra begge sider.
- **Maling eller ikke?** En plet skal være lysere end asfalten rundt om på mindst 70 % af de fotos, der kan se stedet. Er den det på under 40 %, er det en bil, en solplet eller blade, og den fjernes.
- Skygge bruges ikke. Et foto, hvor stedet ligger i skygge, tæller ikke med.
- Lyst grus og fliser ligger også fast. Derfor skal pletten også have form som maling: en lang smal streg, en firkant på række med andre eller en spærreflade.

Vi prøvede det på steder, hvor svaret var kendt. Af 110 målte fortove fandt det 80, sagde "ved ikke" om 20 og tog fejl af 10. Belægning er ikke altid et fortov: på 110 steder uden fortov i kortet svarede det "belægning" 27 gange, for eksempel ved indkørsler og grus. Derfor lukkes et hul kun, når der er fortov på begge sider. Af den maling, der passede med reglerne, lå 95 % fast. Resten viste sig næsten alle at være de mørke felter mellem stregerne, altså ikke maling. I Stensballe fandt det et fortov på 119 m langs vandet, som mangler i statens kort, og det fjernede 72 falske pletter.

### Striber på langs: sådan måles de
Hver vej rulles ud langs sin midterlinje på de lodrette fotos, så en stribe på langs bliver en vandret linje. Dér måles, hvor linjen ligger på tværs, og om den er ubrudt eller har streger i fast takt. I sving skæres midterlinjens hjørner af først, ellers slår striben små buer i det udrullede foto.

Bagefter måles hver fundet linje en gang til, direkte på fotoet og ét foto ad gangen:

- **Bredde.** På tværs af linjen er malingen en lys top. Bredden er toppens bredde i halv højde. Bunden er asfalten lige ved siden af linjen (det mørkeste sted højst 0,7 m ude til hver side, og den lyseste af de to bunde). Der måles fra toppens midte ud til den reneste side og ganges med to, så en lys rabat eller kantsten på den ene side ikke tæller med.
- **Lys.** Hvor mange gråtoner toppen ligger over asfalten.
- **Makker.** Ved en midterlinje med lange streger måles lyset i spor på langs, 4 cm fra hinanden. Det viser, om der ligger en linje mere ved siden af.

Sådan falder målingerne i Stensballe:

| Linje | Målt bredde, midterværdi | 9 ud af 10 stykker ligger |
|---|---|---|
| Smal ubrudt linje (10 cm) | 0,21 m | 0,17-0,30 m |
| Bred ubrudt linje (30 cm) | 0,30 m | 0,23-0,33 m |
| To smalle linjer side om side (30 cm i alt) | 0,37 m | 0,33-0,45 m |
| Slid i hjulsporene | | tit 0,45-0,65 m |

Fotoets punkter er 8 cm, så en linje på 10 cm måles altid bredere, end den er. Grænserne er: fra 0,28 m er linjen bred, og en linje midt på vejen fra 0,33 m er to linjer.

Smal og bred overlapper mellem 0,23 og 0,30 m, når man måler ét stykke ad gangen. Derfor afgøres bredden for hele linjen på én gang og ikke stykke for stykke. Det står under "Bredden" nedenfor.

Smalle linjer lyser for det meste 16-46 gråtoner over asfalten (midterværdi 27), brede 24-46 (midterværdi 39). Slid i hjulsporene lyser 11-13.

### Striber på langs: reglernes mål
Takten (streg + mellemrum) sammenlignes med reglernes. Stregernes afstand måles sikrere end deres længde, så den vejer tungest.

| Linje | Nummer | Streg + mellemrum | Bredde |
|---|---|---|---|
| Vognbanelinje (midterlinje og mellem baner), i byen op til 60 km/t | Q 41.1 | 2,5 + 5 m | 10 cm |
| Vognbanelinje uden for byen, og i byen over 60 km/t | Q 41.1 | 5 + 10 m | 10 cm |
| Ledelinje gennem et kryds | Q 41.2 | fra 0,5 + 1 til 1,25 + 2,5 m | 10 cm |
| Varslingslinje som midterlinje | Q 42.1 | 5 + 2,5 m i byen, 10 + 5 m uden for | 10 cm |
| Varslingslinje mellem baner | Q 42.2 | 2,5 + 1,25 m i byen, 5 + 2,5 m uden for | 10 cm |
| Varslingslinje gennem et kryds, og afbrudt spærrelinje | Q 42.3, Q 42.4 | fra 1 + 0,5 til 2,5 + 1,25 m | 10 cm |
| Spærrelinje | Q 44 | ubrudt | 10 cm |
| To linjer side om side | Q 42/42, Q 44/44, Q 41/42, Q 41/44, Q 42/44 | hver linje sin takt | 10 cm hver, 10 cm imellem |
| Bred kantlinje | Q 46.1 | ubrudt | 30 cm |
| Smal kantlinje | Q 46.2 | ubrudt | 10 cm |
| Bred punkteret kantlinje | Q 47.11 | 2 + 2 m i byen, 4 + 4 m uden for (6 + 6 m på motorvej) | 30 cm |
| Bred punkteret kantlinje i kryds | Q 47.12, Q 47.13 | 1 + 1 m eller 0,5 + 0,5 m | 30 cm |
| Smal punkteret kantlinje | Q 47.2 | 2 + 2 eller 1 + 1 m | 10 cm |

På motorveje er de smalle linjer 15 cm. Dem har vi ikke prøvet.

Reglerne om, hvor linjerne bruges, står i bekendtgørelse nr. 426:
- **§ 178, stk. 4:** der er altid midterlinje foran en vigelinje, en stoplinje og et fodgængerfelt.
- **§ 183:** før en vigelinje eller stoplinje bliver linjen mellem vognbanerne til en spærrelinje på mindst 15 m, varslet af mindst 15 m varslingslinje. I byen er 10 m nok, og varslingslinjen kan udelades.
- **§ 185:** en ubrudt kantlinje bruges kun, hvor der også er midterlinje, og ikke på veje med to baner under 5,8 m.
- **§ 187:** gennem kryds og ved svingbaner er kantlinjen punkteret.
- **§ 188:** kantlinjen er smal, når dens inderkant ligger højst 0,8 m fra kørebanens kant, og bred fra 0,9 m. Mod en cykelbane er den altid bred.

**Bredden.** Takten afgør bredden, når den kun findes for den ene slags (2,5 + 5 m er altid smal, 4 + 4 m er altid bred). Ellers afgør målingen på fotoet. Den samme linje har samme bredde langs hele vejstykket: ubrudte linjer uden for midten samles pr. vejstykke og afstand til midten, og midterværdien af målingerne (vægtet med længden) afgør. Ellers skifter en kantlinje mellem smal og bred hen ad vejen, fordi målingen ligger tæt på grænsen.

**To linjer side om side.** Midt på vejen findes ingen bred linje i reglerne. Er en linje dér for bred til at være én smal linje (fra 0,33 m), er det to smalle linjer med 10 cm imellem, og den tegnes sådan (`"dobbelt": true`).

**Varslingslinje og vognbanelinje side om side (Q 41/42).** På en vej uden for byen ser midterlinjen tit sådan ud: en linje med 10 m streger, og ved siden af den en linje med 5 m streger, der ligger midt for de lange. `striber.py` finder den korte linje i sporene på langs: hen over den lange linje er der maling i hele stregens længde, hen over den korte kun på midten. I Stensballe blev parret fundet 12 steder på fire veje, og målene passede med reglerne: ved 10 m streger var den korte streg 5,05-5,15 m (ét sted 5,6 m) og begyndte 2,5 m inde. Ved 5 m streger var den 2,3-2,55 m og begyndte 1,3 m inde. De tegnes som to linjer med hver sin takt.

**Stregernes afstand.** Reglerne tillader, at længderne afviger fra -5 til +10 %. På en lang vej betyder det noget: er der 15,3 m mellem stregerne i stedet for 15, glider de tegnede streger fem meter væk fra malingen på 250 m. Er afstanden målt på mindst fire streger og inden for det tilladte, tegnes den målte afstand med reglens forhold mellem streg og mellemrum. I filen står reglens takt i `regel`, og de mål, der tegnes, i `stribe` og `mellemrum`.

### Reglerne som si
Fotoet er fuldt af lyse linjer, der ikke er maling. De her ting narrede os, og sådan sies de fra:

| Det lignede en stribe | Sådan sies det fra |
|---|---|
| Kantsten og vejkant | en bred linje under 60 cm fra asfaltens kant er ikke en stribe |
| Slid i hjulsporene og gamle linjer | en ubrudt linje skal lyse mindst 13 gråtoner over asfalten (en bred mindst 20). Den har ingen takt at blive genkendt på, så den skal kunne ses tydeligt |
| Samlinger i asfalten og kanten af en midterrabat | en ubrudt linje tæller kun på en vej, der har striber |
| Kantsten set mellem skygger fra træer ("streger") | streger skal passe med en takt fra reglerne. Der skal være mindst fire i træk, eller tre midt på en vej, der har striber |
| Spærreflader, symboler, trækroner og biler | alt, der måles til 0,58 m eller bredere, er ikke en linje. Grønt tæller som farvet, ikke som hvidt |
| Linjer uden for vejen | alt uden for vejens egen bredde falder fra |

**Har vejen striber?** En vej har kun striber på langs, når der er fundet streger i fast takt på den. På de gennemgående veje (`trunk`, `primary`, `secondary` og `tertiary` i OpenStreetMap) er ét stykke på 6 m nok. På andre veje skal der 60 m til, og mindst 5 % af vejens længde. En villavej uden striber får ingen, uanset hvad fotoet ligner. Der er én undtagelse: en kort ubrudt linje (7-40 m) midt på vejen, der ender ved et fodgængerfelt, en vigelinje eller en stoplinje. Det er spærrelinjen fra § 178 og § 183.

To regler mere er med: en smal kantlinje kræver, at vejen har midterlinje og er mindst 5,8 m bred (§ 185). En linje på langs holder op ved et fodgængerfelt og ved tern.

I Stensballe blev der målt 560 lyse linjer. 302 af dem kom gennem sien. Med makker-linjerne, og fordi en linje deles, hvor den krydser et fodgængerfelt eller tern, blev det til 320 linjer på 13,8 km. Med cykelstiernes striber står der 354 linjer på 15,4 km i filen. Resten var især streger uden en takt fra reglerne (84), svage lyse striber (72) og linjer på veje uden striber (39).

### Striben midt på en cykelsti
En cykelsti med kørsel i begge retninger har en smal punkteret linje, hvor streg og mellemrum er lige lange (§ 113, stk. 5). `stier()` leder efter mindst 8 små streger i fast takt midt på stien, og huller på op til 30 m lukkes. I Stensballe er takten målt til cirka 2 m på 7 stier, altså 1 m streg og 1 m mellemrum. Det blev til 1,6 km.

### Mærker på tværs
De samles af de hvide pletter, `maerker.py` har målt:

| Mærke | Nummer | Sådan genkendes det | Sådan tegnes det |
|---|---|---|---|
| Fodgængerfelt | S 17 | mindst 3 brede striber side om side med 1 m imellem, parallelle med vejen | striber på 0,5 m med 0,5 m imellem. Længden måles på fotoet (reglerne siger mindst 2,5 m i et kryds og mindst 4 m, når feltet ligger for sig selv) |
| Tern ved bump | S 32 | små firkanter tæt på statens linje for bumpets fod, når linjen går på tværs af vejen | skaktern på 0,5 m i 2 eller 3 rækker, på den side af linjen, hvor pletterne ligger (reglerne tillader tern fra 0,3 til 0,5 m) |
| Vigelinje (hajtænder) | S 11 | små pletter på række med fast afstand, som er bredere i den ene ende end i den anden. Det måles på hvert foto, og den smalle ende er spidsen | trekanter 0,5 m brede og 0,6 m høje med 0,3-0,5 m imellem. Spidsen peger mod den, der skal holde tilbage |
| Stoplinje | S 13 | skrives i hånden | ubrudt linje, 30 eller 50 cm |

Fodgængerfeltets længde måles som lyset på stribernes pladser minus lyset på pladserne imellem dem. Pletterne alene giver for korte striber, når malingen er slidt i hjulsporene.

I Stensballe blev der fundet 5 fodgængerfelter, 52 felter med tern og 42 rækker hajtænder. De er alle set efter på fotoet: 51 af ternfelterne og alle rækker hajtænder er rigtige. Det sidste ternfelt var solpletter under et træ og er fjernet i hånden.

### Det, der er tilbage: maling eller ikke maling
De pletter, der ikke blev til en linje eller et mærke, tegnes, som de er målt. Mange af dem er bare noget lyst. `ikke_maling()` sorterer dem:

| Plet | Hvad der sker |
|---|---|
| på et hus, eller ved siden af vejen og ikke ved en afmærket cykelsti | fjernes |
| en hel, bred flade (over 1 m på begge led) på vejen eller en p-plads | fjernes. Det er en bil, en tagkant eller en indkørsel i sol |
| på en mindre vej, over 14 m fra en stor vej | fjernes, medmindre den er en lang, smal streg, en af mindst tre ens streger på række, tæt på et fodgængerfelt, tern eller hajtænder, eller omgivet af mindst fire andre pletter, der er beholdt |
| flytter sig fra foto til foto | fjernes |
| ligger fast på alle fotos og har form som maling | tegnes, også på en mindre vej |
| resten | tegnes, som den er målt |

**Spærreflader** er målt som én stor plet med hele yderkanten. `striber.py` måler de mørke felter mellem stregerne på fotoet (`felter` i filen), og de skæres ud, før pletterne sorteres. Ellers bliver fladen hvid over det hele og ligner en bil.

Af 4071 målte pletter er 768 tilbage som pletter i Stensballe. Resten er blevet til rigtige linjer og mærker eller er sorteret fra.

### P-båse

En lys streg på en p-plads kan være en bil, en kantsten eller en fuge mellem to fliser. Derfor tæller en streg kun, når den står på række med andre:

| Regel | Mål |
|---|---|
| Afstand mellem stregerne | 2,2-2,7 m, ens i hele rækken |
| Stregernes længde | 3,7-11,5 m. De lange er to båse, der støder op til hinanden |
| Streger i en række | mindst fire, og mindst 60 % af rækkens pladser skal være set på fotoet |
| Mangler der en streg inde i rækken | den tegnes med: dér holder der en bil |
| Ud over rækkens ender | der gættes ikke |
| Uden for de p-pladser, OpenStreetMap kender | mindst én række på syv streger. Ellers er det tit en indkørsel med store fliser |
| Bredde på kortet | 10 cm |

Mangler der belægning under en række, lægges den på, også i gangen mellem to rækker. De parkerede biler holder i båsene.

60 %-reglen er der på grund af træerne. Under en krone er der så mange lyse prikker, at nogle af dem altid står med den rigtige afstand.

### Broer

En bro må ikke løfte jorden under sig. Ellers bliver den til en dæmning. Sådan gør vi:

1. OpenStreetMap siger, hvilke veje og stier der er en bro.
2. Statens kort har en streg langs hver side af broen. Det stykke, der ligger tættest på vejen, er åbningen. Stregerne knækker udad, hvor væggene begynder.
3. `byg.py` jævner vejene som altid og graver så åbningen ud: til 2,2 m under vandet, eller ned til den nederste vej.
4. Vandet på kortet går hele vejen under broen.
5. Siden tegner dækket, væggene og rækværket. Dækket går 3,3 m ind over land i hver ende, for terrænet har kun et punkt for hver 1,5 m og kan ikke være lodret.

| Under broen | Sådan tegnes den |
|---|---|
| vand, vej ovenpå | fortov, kantsten og striber fortsætter hen over dækket |
| vej, vej ovenpå | den øverste vejs striber må ikke ligge på den nederste vej |
| vådt stykke, ingen kanter i statens kort | en gangbro af brædder lige over jorden |

Kortene ved ikke, hvordan en bro ser ud. Se den på et skråfoto fra siden, og skriv stilen i `<område>_ret.json`: `"broer": {"<nummer i OpenStreetMap>": {"stil": "gitter", "grund": "..."}}`. Stilene er `beton`, `gitter` (stål med gitter i siden), `hvid` (hvidt rækværk) og `trae` (brædder uden rækværk).

### Gadelygter

Lygterne står, hvor statens kort har målt en mast, og OpenStreetMap siger, at den er en lygte. Armen vender ind over den nærmeste vej. Står masten ved en sti og ikke ved en vej, vender den ind over stien.

| Lygte | Højde | Arm |
|---|---|---|
| Stor vej | 8 m | 1,7 m |
| Villavej | 5,6 m | 1 m |
| Sti | 4 m | 0,6 m |
| På en midterhelle | 8 m | en arm til hver side |

Højderne er skøn. Uden for de målte områder står lygterne efter en regel med fast afstand.

### Vejskilte

Skiltenes plads findes ikke i de åbne kort. De sættes efter reglerne ud fra det, der er målt på vejen, og kan stå anderledes i virkeligheden:

| Skilt | Hvor |
|---|---|
| Vigepligt | til højre ved hajtænderne, eller hvor OpenStreetMap har vigepligt |
| Fodgængerfelt | til højre, 2 m før feltet, i begge retninger |
| Pil til højre | på begge ender af en smal helle midt på vejen |
| Busstop og byskilt | fra OpenStreetMap |
| Fartgrænse | hvor grænsen skifter i OpenStreetMap |
| Vejnavn | på hjørnet, hvor vejen går ud fra en større vej |

Alle skilte står mindst en halv meter fra kørebanen og aldrig i et hus.

## Filerne

### `data/veje/<område>_ting.json`
```json
{"heller": [[x, y, x, y, ...]],
 "riste":  [[x, y]],
 "master": [[x, y]],
 "bump":   [[x, y, x, y, ...]],
 "fortov": [[x, y, "f"]]}
```
Alle tal er kortets meter: x mod øst og y mod nord fra byens midte. Ristene gemmes, men tegnes ikke endnu. Masterne bruges af `vejudstyr.py`.

### `data/veje/<område>_striber.json`
```json
{"linjer": [
   {"vej": 26710902, "bredde": 0.1, "regel": "2.5+5", "stribe": 2.492, "mellemrum": 4.984, "fase": 7.44, "side": -0.17, "punkter": [[x, y], [x, y]]},
   {"vej": 109569139, "bredde": 0.1, "regel": "10+5", "stribe": 10.112, "mellemrum": 5.056, "fase": 15.14, "side": 0.2, "punkter": [[x, y], [x, y]]},
   {"vej": 109569139, "bredde": 0.1, "regel": "5+10", "stribe": 5.056, "mellemrum": 10.112, "fase": 2.5, "side": 0.0, "punkter": [[x, y], [x, y]]},
   {"vej": 334669506, "bredde": 0.3, "stribe": 0, "mellemrum": 0, "side": 4.7, "punkter": [[x, y], [x, y]]},
   {"vej": 26710902, "bredde": 0.1, "stribe": 0, "mellemrum": 0, "dobbelt": true, "side": -0.03, "punkter": [[x, y], [x, y]]}],
 "maerker": [
   {"slags": "gang", "midte": [x, y], "retning": 13.6, "striber": [0, 1, 2, 3, 4, 5, 6, 7], "afstand": 1.03, "laengde": 3.75, "skaev": -0.03, "forskudt": 0.46},
   {"slags": "tern", "linje": [[x, y], [x, y]], "side": -1, "raekker": 3, "tern": 0.5},
   {"slags": "tand", "linje": [[x, y], [x, y]], "spids": [0.2, -1], "afstand": 0.9},
   {"slags": "stop", "linje": [[x, y], [x, y]], "bredde": 0.3}],
 "felter": [[x, y, x, y, ...]]}
```
- `vej` er vejstykkets nummer i OpenStreetMap. `side` er afstanden fra vejens midterlinje, plus til venstre.
- `stribe` 0 er en ubrudt linje. Ellers er `regel` takten fra reglerne, og `stribe` og `mellemrum` er de mål, der tegnes (reglens, strakt til den målte afstand). `fase` er, hvor langt inde på linjen den første streg begynder.
- `dobbelt` er to linjer af den bredde med én linjes bredde imellem.
- Linje to og tre i eksemplet er et par: varslingslinje og vognbanelinje side om side. De står som to linjer, 20 cm fra hinanden.
- `gang`: `retning` er vejens retning i grader (0 = øst, 90 = nord). `striber` er de pladser på tværs af vejen, der har en stribe. Et hul på tre eller flere er en helle.
- `tern`: rækkerne ligger på `side` af linjen (1 = til venstre, -1 = til højre).
- `tand`: `spids` er den retning, spidsen peger.
- `felter` er de mørke felter mellem stregerne i spærreflader.

### `data/veje/<område>_skraa.json`
```json
{"fortov":  [[x, y, "b", 4.5]],
 "huller":  [[x, y, "g", null]],
 "pletter": [[x, y, 0.91, 11, 5, 1.24]]}
```
- `fortov` er de punkter fra `_ting.json`, der var i tvivl, og `huller` er steder, hvor fortovet mangler: `b` belægning, `g` græs eller `?` ved ikke, og hvor meget lysere belægningen er end kørebanen.
- `pletter`: hvor stor en del af fotoene der viser pletten, hvor mange fotos der kan se stedet, fra hvor mange retninger, og plettens størrelse i m².

### `data/veje/<område>_ret.json`: rettelser i hånden
De to filer ovenfor skrives forfra, hver gang scriptene kører. Rettelser skrives derfor i deres egen fil, som lægges oven på:
```json
{"fortov": [{"punkt": [4400, 1149], "radius": 40, "slags": "f", "grund": "fliser hele vejen, set på stedet"}],
 "fjern":  [{"punkt": [3610, 902], "radius": 4, "grund": "samling i asfalten, ikke en stribe"}],
 "behold": [{"punkt": [4067, 565], "radius": 6, "grund": "rigtige tern ved et bump, som ikke er med i statens kort"}],
 "linjer": [],
 "maerker": [{"slags": "stop", "linje": [[4012.5, 1201.0], [4015.8, 1200.2]], "bredde": 0.3}]}
```
- `fortov` giver alle målepunkter i omkredsen den slags, du skriver.
- `fjern` fjerner striber og pletter i omkredsen. En linje, der går videre ud af omkredsen, bliver stående dér. Med `"kun": "regel"` fjernes kun det, der er tegnet efter reglerne, og malingen tegnes i stedet, som den er målt.
- `ikke_belaegning` fjerner belægning inden for et omrids. Nedslidt græs i en hestefold kan ligne grus på fotoet.
- `belaegning` lægger belægning dér, hvor luftfotoet ikke kunne se den, fx i en skygget gård: `{"slags": "lys", "omrids": [[x, y], ...], "huller": [[[x, y], ...]], "grund": "..."}`. Slags er `graa`, `lys`, `roed` eller `jord`, og huller er bede. Den virker også lige uden for det målte felt, men dér er farven altid lys.
- `behold` beholder målte pletter i omkredsen, også når de ellers ville blive sorteret fra.
- `linjer` og `maerker` skrives i samme form som i stribe-filen.

Eksemplet under `behold` er fra Stensballe, som har både `fjern`, `behold`, `ikke_belaegning`, `belaegning` og `broer`. Skriv altid en kort grund. Skriv aldrig noget om personer eller private forhold.

### På siden
`byg.py` pakker kantstenene i `kant` for hvert målt område: linjer delt i felter på 125 m med slags, punkter, fortovets bredde og kantstenens højde. `side/by.js` bygger kantsten, fortov og striber som rigtige flader inden for 250 m fra den, der ser (120 m på små skærme). Længere væk er de malet i jordens billede. Det koster næsten ingenting: nede på gaden blev det til under 10 tusind trekanter mere ud af 1-2 millioner, og tiden pr. billede var den samme før og efter. `B.løft(x, y)` siger, hvor meget fortovet er hævet i et punkt, så den, der går, kommer op på fortovet.

## Tjek

Kør `vejtjek.py` mindst fem steder i området: et kryds, et fodgængerfelt, et bump, en villavej og en stor vej. Billedet viser det, kortet vil tegne, oven på fotoet: røde striber, blå kant af kørebanen, gul kant af fortovet og prikker for fortovets slags.

- [ ] De røde striber ligger oven på den hvide maling, ikke ved siden af
- [ ] Stregerne begynder og slutter, hvor malingen gør, også i den anden ende af en lang vej
- [ ] En kantlinje er lige så bred som på fotoet, og den skifter ikke bredde hen ad vejen
- [ ] Et fodgængerfelt har lige så mange striber som på fotoet, og de er lige så lange
- [ ] Tern ligger på den rigtige side af bumpets fod
- [ ] Hajtændernes spids peger mod den vej, der skal holde tilbage
- [ ] Der er ingen røde streger på villaveje uden striber
- [ ] Prikkerne for fortovets slags skifter ikke frem og tilbage på samme strækning
- [ ] Fortovet har ingen huller midt på en strækning
- [ ] Ingen biler eller tagkanter er tegnet som maling, og spærreflader har mørke felter mellem stregerne
- [ ] Den blå kant følger asfaltens kant på fotoet

### Se nærmere på ét sted
`vejtjek.py` viser de tre fotos lagt oven på hinanden. Det gør linjer smallere, end de er, og et rødt gitter oven på en hvid linje kan ligne tern. Er du i tvivl, så brug `vejlup.py`:

```bash
python data/vejlup.py horsens stensballe foto   5064 1806 14 8 --noegle ~/noegle.txt   # de tre fotos hver for sig, uden streger
python data/vejlup.py horsens stensballe profil 4918 1744 --noegle ~/noegle.txt        # lyset på tværs af den nærmeste linje
python data/vejlup.py horsens stensballe langs  5064 1806 --noegle ~/noegle.txt        # lyset i ni spor på langs
```

`profil` skriver lyset (0-255) for hver 8 cm på tværs af linjen, én række pr. foto. Linjen er toppen i midten. Læs, hvor bred toppen er, og hvad der ligger på hver side: asfalt (jævnt), en lys rabat (lidt lysere end asfalten) eller græs (meget mørkere).

`langs` skriver ni spor, 8 cm fra hinanden. `#` er maling, og ét tegn er 25 cm. Sådan ser en varslingslinje med en vognbanelinje ved siden af ud: de øverste spor har maling i 10 m, og de nederste kun i de midterste 5 m.

```
 -0.08 m  ..........########################################..........
  0.00 m  ..........########################################..........
  0.08 m  ....................####################....................
  0.16 m  ....................####################....................
```

### Byg og gå en tur
Kør så `byg.py`, og læs tre linjer i det, den skriver:
```
striber efter reglerne 3167 flader i 452 ting; målte pletter tilbage 768 af 4071
kantsten 516 stykker 30.4 km, heraf med fliser 10.4 asfalt 19.4 sænket ved indkørsler 4.5 rabat 0.2 heller 28
stammer på stier: flyttet til kanten 3307 fjernet 631 tilbage på en sti 0
```
Tallene er fra Stensballe. Den sidste linje skal ende på 0: ingen træer står på en sti.

Start til sidst siden, og gå en tur: op på et fortov, over et fodgængerfelt og hen over en helle.

## Det lærte vi

Hver af de her kostede en omgang. Læs dem, før du retter i en regel.

- **Tre fotos lagt oven på hinanden lyver om bredden.** Midterværdien af tre fotos gør en linje smallere og visker svage streger ud. Bredde og makker-linjer måles derfor på ét foto ad gangen, og midterværdien tages af målingerne, ikke af billederne.
- **Bunden er asfalten, ikke græsset.** Da vi målte linjens bredde mod det mørkeste ved siden af, blev en kantlinje ved en grøn rabat målt til over en meter, og 330 m rigtig linje faldt fra som "for bred". Bunden skal være asfalten lige ved siden af linjen.
- **En linje kan have noget lyst på den ene side.** En lys rabat, en kantsten eller gammel maling gør toppen skæv. Mål fra toppens midte ud til den rene side.
- **Gamle mål er ikke en facitliste.** Den første breddemåling kunne ikke skelne smal fra bred. På de 63 linjer, hvor takten røbede svaret, gav den 35 fejl, og stadig 14 med den bedste grænse. Prøv altid en ny måling mod linjer, hvor reglerne giver svaret: 2,5 + 5 m er smal, 4 + 4 m er bred.
- **Slid ligner linjer.** Hjulsporene på en stor vej er lyse bånd, flere hundrede meter lange. De lyser 11-13 gråtoner over asfalten. Maling lyser næsten altid over 16.
- **En "dobbeltlinje" var to forskellige linjer.** Først tegnede vi midterlinjen uden for byen som to ens linjer. Sporene på langs viste en lang og en kort streg. Kig på langs, ikke kun på tværs.
- **Reglens takt glider.** Malingen må afvige 10 %. Tegn den målte afstand, ellers passer stregerne kun midt på vejen.
- **Et rødt gitter oven på en hvid linje ligner tern.** Vi troede på et ternfelt, fordi tjek-billedet så rigtigt ud. Fotoet uden streger viste en kileformet linje. Se på fotoet alene, før du dømmer.
- **Træer ligner græs.** Næsten alle huller i fortovene var trækroner og hække set oppefra. Grønt på fotoet betyder ikke, at der er græs på jorden.
- **En klynge af små firkanter er ikke tern.** Den regel gav 77 ekstra felter, og ingen af dem var rigtige. Tern findes kun ved bump.
- **Mål spidsen, gæt den ikke.** Hajtændernes retning blev først gættet ud fra vejene, og det var forkert i 6 af 42 rækker.
- **En regel, der fjerner, skal også ses efter.** Da vi sorterede brede, hvide flader fra som biler, røg elleve rigtige spærreflader med. Lav et ark med små udsnit af alt det, en regel fjerner, og se det igennem.
- **Et navn, der findes i forvejen.** `foto.py` har `BRED` (områdets bredde). Kald ikke din egen grænse det samme.

## Det mangler

Det her er ikke løst endnu. Tag gerne fat:

- **Skråfotos til resten.** `vejskraa.py` ser kun på fortove og pletter. Det samme kan bruges til tern og striber under træer. Af de 495 fortovspunkter i tvivl er 333 stadig "ved ikke", fordi træet dækker fra alle sider, eller stedet ligger i skygge.
- **Fortovets slags er et skøn.** Fliser og asfalt kan ikke altid skelnes på farven. Måske kan de to rækker fliser med brosten imellem ses som striber langs kantstenen på de lodrette fotos.
- **Cykelsti mellem kantsten og fortov** tegnes som fortov.
- **Ubrudt linje med en punkteret ved siden af** (Q 41/44 og Q 42/44) findes ikke. Den tegnes som én linje eller som to ubrudte.
- **Ledelinjer gennem kryds** med en takt midt i reglernes spænd (fx 1 + 2 m) genkendes ikke. De tegnes som pletter.
- **Tern ved bump, som ikke er i statens kort,** tegnes som pletter og kræver `behold`.
- **Veje uden målte felter.** Nogle markveje mod nord er tegnet som kørebane, men de hvide pletter er ikke målt dér.
- **Huller i fortovet ved hjørner** og huller over 75 m lukkes ikke.
- **En stribe, der deles af et bump,** kan blive målt som streger.
- **Huller i en ubrudt linje** under træer og biler lukkes ikke. I en rundkørsel ligger den inderste linje derfor i stykker.
- **Korte stykker midterlinje** med kun to streger (mellem et kryds og et fodgængerfelt) genkendes ikke. De tegnes som pletter, hvis malingen kan ses.
- **Pile, cykelsymboler, spærreflader og p-båse** tegnes som målte pletter, ikke efter reglerne. Bilag 5 har faste længder for pile og symboler, så de kan tegnes rigtigt, når de er genkendt.
- **Stoplinjer** genkendes ikke. De kan skrives i hånden.
- **Smal linje helt ude ved kanten** kan være kantstenens lyse overside. På en vej med midterlinje tegnes den som kantlinje.
- **Sænket kantsten** findes kun, hvor der ligger belægning bag fortovet. Ved fodgængerfelter er kantstenen ikke sænket.
- **Riste** fra statens kort er gemt, men tegnes ikke.
- **Broer uden for de målte områder** tegnes ikke endnu. Dér går vejen hen over en dæmning.
- **Skilte fra virkeligheden.** De står efter reglerne. En liste med rigtige skilte fra gaden ville være bedre.
- **Spærreflader og pile på p-pladser** tegnes kun, hvor asfalten er mørk.
- **Kantsten langs græs uden fortov** tegnes ikke. Højdemodellen viser et spring mange af stederne, men en skråning giver også et spring, så det skal prøves mod fotos først.
- **Motorveje** er ikke prøvet (linjer på 15 cm og 6 + 6 m).
- **Uden for de målte områder** er veje og fortove stadig skøn ud fra OpenStreetMap.
