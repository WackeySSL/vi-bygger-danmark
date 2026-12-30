# Kortdata og vilkår

Koden er under MIT-licensen (se `LICENSE`). Kortdata har deres egne vilkår, og kilderne skal altid kunne ses på siden under "Om kortet".

| Hvad | Kilde | Vilkår |
|---|---|---|
| Veje, huse, søer, områder og navne | OpenStreetMaps bidragydere | [ODbL](https://opendatacommons.org/licenses/odbl/). Data, der er lavet ud fra OpenStreetMap, skal deles under samme licens. Det gælder også `side/horsens.json`. |
| Terræn | Danmarks Højdemodel, Klimadatastyrelsen, via Mapterhorn | Kilden skal nævnes |
| Trækroner | Meta og World Resources Institute | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Skel (mangler endnu) | Matriklen, via [Datafordeleren](https://datafordeler.dk) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## Skel
Skel hentes fra Matriklen på Datafordeleren. Det er gratis, men kræver en nøgle, som man selv opretter. **Nøglen må aldrig ligge i projektet.**

Når du har jordstykkerne som en GeoJSON-fil med bredde- og længdegrader (EPSG:4326):
```bash
python data/skel.py horsens jordstykker.geojson
```
Så dukker valget "Vis skel" op på siden. Skel på et kort er vejledende. Kun en landinspektør kan fastslå, hvor et skel går.

Brug ikke data fra Google Maps, Google Street View, Krak eller andre lukkede kort. Deres vilkår passer ikke med et åbent projekt.
