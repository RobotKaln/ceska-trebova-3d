# Česká Třebová in 3D

3D models of Česká Třebová, a railway town in the Czech Republic: the old square, the streets by the station, the parks, churches and a pub, and the map data they stand on. The buildings stand on their real footprints and the ground follows the lidar survey.

The models were made for the browser game [Heroes of Třebová](https://heroes.kaln.cz).

*Česky: [níže na stránce](#česky).*

![Staré náměstí](previews/namesti.webp)

## What is inside

| Folder | Content |
|---|---|
| `assets/<zone>/<zone>.glb` | One part of the town or one interior |
| `assets/<zone>/world.json` | Its ground heights, walls and spots, as the game uses them |
| `assets/hrbitov.glb`, `assets/world.json` | The same for the old cemetery |
| `assets/worldmap.json` | Where each zone lies in the town |
| `assets/chars/` | Figures: KayKit adventurers and skeletons, a horse, railway people |
| `objects/` | Small things: hay wagon, lantern, benches, geese, a class 534 steam locomotive |
| `map/` | The whole town as data: houses, streets, trees, terrain |
| `map/fetch.py`, `map/tif.py` | The script that made the data in `map/` |
| `previews/` | The pictures on this page |

### Outdoors

| Zone | What it shows | Preview |
|---|---|---|
| `namesti` | Staré náměstí, the old square with the town halls, St James's Church and the museum | [<img src="previews/namesti.webp" width="320" alt="namesti">](previews/namesti.webp) |
| `hrbitov` | The old cemetery with the rotunda of St Catherine | [<img src="previews/hrbitov.webp" width="320" alt="hrbitov">](previews/hrbitov.webp) |
| `hornimesto` | Horní město and Tyršovo náměstí with the grammar school | [<img src="previews/hornimesto.webp" width="320" alt="hornimesto">](previews/hornimesto.webp) |
| `moravska` | Moravská street, the old house with a wooden gallery in Kobylí důl and the small chapel | [<img src="previews/moravska.webp" width="320" alt="moravska">](previews/moravska.webp) |
| `nadrazi` | Náměstí Jana Pernera, by the station | [<img src="previews/nadrazi.webp" width="320" alt="nadrazi">](previews/nadrazi.webp) |
| `krucifix` | The stone crucifix of 1762 | [<img src="previews/krucifix.webp" width="320" alt="krucifix">](previews/krucifix.webp) |
| `vila` | Vyskočilova vila and Nové náměstí | [<img src="previews/vila.webp" width="320" alt="vila">](previews/vila.webp) |
| `javorka` | Javorka park with its water pavilions | [<img src="previews/javorka.webp" width="320" alt="javorka">](previews/javorka.webp) |
| `nahorach` | The pilgrimage chapel Na Horách and the stations of the cross | [<img src="previews/nahorach.webp" width="320" alt="nahorach">](previews/nahorach.webp) |
| `parnik` | Parník, the prayer house by the railway | [<img src="previews/parnik.webp" width="320" alt="parnik">](previews/parnik.webp) |
| `prazskeho` | Pražského street | [<img src="previews/prazskeho.webp" width="320" alt="prazskeho">](previews/prazskeho.webp) |
| `nasplave` | Na Splavě | [<img src="previews/nasplave.webp" width="320" alt="nasplave">](previews/nasplave.webp) |

Two places follow someone else's drawings:

- **Nové náměstí** in `vila` is drawn after the town's revitalisation study from December 2024 (PČDP). It is a plan, not the present square.
- **The prayer house** in `parnik` follows the architect's visualisations published at [kostelnatrati.cz](https://kostelnatrati.cz).

### Indoors

The rooms are free versions of the real ones, made for the game.

| Zone | What it shows | Preview |
|---|---|---|
| `kostel` | St James's Church | [<img src="previews/kostel.webp" width="320" alt="kostel">](previews/kostel.webp) |
| `radnice` | The old town hall | [<img src="previews/radnice.webp" width="320" alt="radnice">](previews/radnice.webp) |
| `hospoda` | A pub. `club13`, `horska` and `nadrazka` use the same model and have only their own `world.json` | [<img src="previews/hospoda.webp" width="320" alt="hospoda">](previews/hospoda.webp) |
| `nastupiste` | A station hall with platforms | [<img src="previews/nastupiste.webp" width="320" alt="nastupiste">](previews/nastupiste.webp) |
| `expres` | The inside of a night train | [<img src="previews/expres.webp" width="320" alt="expres">](previews/expres.webp) |

### Invented for the game

These places do not exist in the town.

| Zone | What it shows | Preview |
|---|---|---|
| `krypta` | A crypt | [<img src="previews/krypta.webp" width="320" alt="krypta">](previews/krypta.webp) |
| `hladomorna` | A dungeon | [<img src="previews/hladomorna.webp" width="320" alt="hladomorna">](previews/hladomorna.webp) |
| `stola` | A mine | [<img src="previews/stola.webp" width="320" alt="stola">](previews/stola.webp) |
| `hlubina` | A deep cave | [<img src="previews/hlubina.webp" width="320" alt="hlubina">](previews/hlubina.webp) |

### Small objects

![Small objects](previews/objects.webp)

The models are simplified and made for a game. Do not use them for surveying, building or navigation.

## What was left out

The game's heroes are not here, because the licence of some of their parts does not allow passing them on as files. Two statues, Sbratření and Sen, are missing because they are still under copyright; only a plain base stands in their place. Details of private homes and the names of small firms that carry a person's name were left out too.

The Blender files and the scripts that build the models are not in this repository.

## Units and axes

- Everything is in metres.
- GLB files: y up, x east, z south.
- `world.json` and `map/`: x east, y north, z up.
- The common origin is the centre of Staré náměstí, 49.901705 N, 16.447964 E. Height zero is the ground there.
- Each zone has its own origin. Its place in the town is `zones.<zone>.origin` in `assets/worldmap.json`.
- `map/ground.i16`: heights in centimetres, 16-bit integers, row by row from the south-west. `map/ground.json` gives the size and the step.

## Opening the models

Most GLB files use meshopt compression and WebP textures. three.js and Babylon.js read them once you turn on the meshopt decoder. For tools that cannot, make a plain copy:

```sh
npx @gltf-transform/cli copy assets/namesti/namesti.glb plain.glb
npx @gltf-transform/cli dequantize plain.glb plain.glb
npx @gltf-transform/cli png plain.glb plain.glb --formats "*"
```

`map/fetch.py` downloads the map and terrain again and overwrites the files in `map/`. What it needs is written at its top. A new run takes all names from OpenStreetMap as they are there.

## Licence

| What | Licence |
|---|---|
| Models in `assets/` and `objects/` and pictures in `previews/`, except the figures named below | [CC BY 4.0](LICENSE), © Tomáš Kalina |
| Data: `map/town.json`, `map/trees.json`, `assets/world.json`, `assets/<zone>/world.json`, `assets/worldmap.json` | [ODbL 1.0](LICENSE-DATA) |
| `map/ground.i16`, `map/ground.json` | [CC BY 4.0](LICENSE), from ČÚZK data |
| Scripts: `map/fetch.py`, `map/tif.py` | [MIT](LICENSE-CODE) |
| KayKit figures in `assets/chars/` | CC0, see [Adventurers](assets/chars/LICENSE-KayKit-Adventurers.txt) and [Skeletons](assets/chars/LICENSE-KayKit-Skeletons.txt) |
| `assets/chars/Horse.glb` | MIT, © Microsoft, see [its licence](assets/chars/LICENSE-Microsoft-Rocketbox.txt) |

If you use the models, please credit them like this:

> Česká Třebová in 3D by Tomáš Kalina, CC BY 4.0. Map data © OpenStreetMap contributors (ODbL). Terrain: ČÚZK (CC BY 4.0).

If you change the map data and share the result, share it under the ODbL too.

## Attribution

- **Map data:** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database License. Houses, streets, places and footprints come from there.
- **Terrain and building heights:** [ČÚZK](https://www.cuzk.gov.cz/), data downloaded in 2026, digital models DMR 5G, DMP 1G and DMP OK, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: cut out, resampled, smoothed and moved to a local frame.
- **Textures:** [Poly Haven](https://polyhaven.com/), CC0. Two were recoloured.
- **Figures:** KayKit Adventurers and KayKit Skeletons by [Kay Lousberg](https://kaylousberg.com/), CC0.
- **Horse:** [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), MIT. Changed: recoloured and compressed.
- **References:** photos on [Wikimedia Commons](https://commons.wikimedia.org/), the [Heritage Catalogue of the National Heritage Institute](https://pamatkovykatalog.cz/), and the architects' photos of the town museum (KIP). None of the photos is included here.

The names of firms and places in the map data come from OpenStreetMap. This project is not connected with them.

## Mistakes

Does a house look wrong? Open an issue with its address and, if you can, your own photo. Wrong map data is best fixed in [OpenStreetMap](https://www.openstreetmap.org/), where everyone gains from it.

## Česky

Tady jsou 3D modely České Třebové: Staré náměstí, okolí nádraží, Javorka, Horní město, kostel sv. Jakuba a další místa. Domy stojí na svých skutečných půdorysech a terén odpovídá výškovým datům ČÚZK. Modely vznikly pro hru [Heroes of Třebová](https://heroes.kaln.cz) a jsou zjednodušené.

- **Co s nimi můžete dělat:** používat je, upravovat a šířit, i ve škole nebo v komerčním projektu. Stačí uvést autora a zdroje dat podle části [Licence](#licence). Upravená mapová data šiřte dál pod stejnou licencí ODbL.
- **Nové náměstí** je nakreslené podle studie revitalizace z prosince 2024 (PČDP). Dnešní náměstí vypadá jinak.
- **Co tu chybí:** sochy Sbratření a Sen, protože je ještě chrání autorské právo, postavy hrdinů ze hry a podrobnosti soukromých domů.
- **Když něco nesedí:** založte issue s adresou domu a nejlépe s vlastní fotkou.
