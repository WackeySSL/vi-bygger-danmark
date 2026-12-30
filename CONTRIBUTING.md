# Sådan kan du være med

Alle er velkomne, uanset om du kan programmere.

## Uden kode: ret kortet
Tryk på et hus eller et sted på kortet, og vælg **Ret huset i OpenStreetMap** eller **Mangler der noget her? Tilføj det**. Så åbner du det samme sted i [OpenStreetMap](https://www.openstreetmap.org), som kortet bygges af, og som alle må rette i. Du skal have en gratis konto dér. Rettelser dér kommer med, næste gang byen bliver bygget. Især det her kan ses:
- **Etager** (`building:levels`): så får huset den rigtige højde i stedet for et skøn
- **Bygningens type** (`building`), fx rækkehus, kirke eller skole
- **Manglende huse, stier, søer og navne**

Ret kun det, du selv ved eller har set. Skriv ikke af fra andre kort.

## Meld en fejl
Opret en sag under **Issues**. Skriv, hvor på kortet det er, og sæt gerne et billede ind.

## Med kode
1. Lav din egen kopi af projektet (**Fork**), og ret i en ny gren.
2. Prøv det i browseren, både på computer og i et smalt vindue.
3. Send en **Pull request**, og skriv kort, hvad der er ændret. Vis før og efter, hvis det kan ses.

Det holder vi fast i:
- Rene webfiler uden byggetrin, og kun relative stier
- Intet må hentes fra andre sider, når kortet kører
- Det skal også kunne køre på en telefon
- Tekst på siden er på dansk og i almindelige ord
- Brug ikke æ, ø og å i navne inde i GLSL-kode. Det giver fejl

## Byg en ny by
1. Lav `data/byer/<by>.json`. Brug `horsens.json` som forbillede. Det eneste, der skal være med, er:
   - `navn`
   - `midte`: bredde- og længdegrad for et offentligt sted midt i byen, fx et torv. Brug aldrig en privat adresse
   - `halv`: hvor mange meter kortet går ud fra midten mod øst/vest og nord/syd, højst 10000. Horsens bruger 8500 og 7000
2. Hent og byg. Første gang skal du bruge Python 3 og fire pakker:
```bash
pip install -r data/krav.txt
```
```bash
python data/hent.py <by>
```
```bash
python data/byg.py <by>
```
3. Start siden som beskrevet i [README.md](README.md), og åbn `http://127.0.0.1:8787/?by=<by>`

For Horsens henter scriptet omkring 65 MB. Hent ikke den samme by igen og igen: OpenStreetMaps server drives af frivillige.

Målte huse ligger i `data/huse/`. Er et tag forkert, kan du rette det dér. [DATA.md](DATA.md) forklarer, hvad tallene betyder.

Kendte bygninger kan rettes under `huse` i byens fil: højde, tag og farver. `Fængslet` i Horsens er et eksempel.

## Det går ikke
- Private oplysninger: hvem der bor hvor, nummerplader, alarmer, kameraer eller indretning af folks hjem
- Rigtige firmaers logoer og bilmærkers navne eller kendetegn
- Data fra kort, der ikke er frie (se [DATA.md](DATA.md))

## Omgangstone
Vær venlig, og gå efter sagen og ikke personen. Den, der chikanerer andre, bliver lukket ude.
