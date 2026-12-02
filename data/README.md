# Instances and distance matrices

This folder contains the nine instances used in the dissertation (see the
[README](../README.md) at the root of the repository) and the nationwide
distance matrices from which they were built.

Vehicles leave the rental stores of a car rental company, pass through an
inspection facility and are delivered to its resale stores. The problem is to
choose the candidate municipalities that host an inspection facility,
minimising the total freight cost and the number of facilities. Supplies,
demands and candidate municipalities are fixed in each instance; the cost of
moving one vehicle is the road distance in kilometres.

## Instances

| ID | Folder | Rental + resale stores | Candidate scope | Candidates | Vehicles |
|---:|---|---:|---|---:|---:|
| 1 | `inst01_17_same_cities` | 12 + 5 | same cities | 11 | 420 |
| 2 | `inst02_17_region` | 12 + 5 | region | 83 | 420 |
| 3 | `inst03_17_state` | 12 + 5 | state (Minas Gerais) | 853 | 420 |
| 4 | `inst04_38_same_cities` | 29 + 9 | same cities | 26 | 4,500 |
| 5 | `inst05_38_region` | 29 + 9 | region | 779 | 4,500 |
| 6 | `inst06_38_state` | 29 + 9 | state (Minas Gerais) | 853 | 4,500 |
| 7 | `inst07_369_same_cities` | 255 + 114 | same cities | 217 | 34,620 |
| 8 | `inst08_369_region` | 255 + 114 | region | 5,514 | 34,620 |
| 9 | `inst09_369_country` | 255 + 114 | country | 5,565 | 34,620 |

Candidate scopes: *same cities* contains only the municipalities that host a
store; *region* contains every municipality inside the latitude-longitude
rectangle that encloses the stores; *state* contains all municipalities of the
state of Minas Gerais; *country* contains all 5,565 Brazilian municipalities.
In every instance, total supply equals total demand.

## Files

- `municipalities.csv`: identifier, name, state, state code, longitude and
  latitude of the 5,565 Brazilian municipalities. The identifier is the one
  used in all other files.
- `instances/<folder>/instance.json`:
  - `rental_stores`: list of `{id, municipality, supply}`;
  - `resale_stores`: list of `{id, municipality, demand}`;
  - `candidates`: identifiers of the candidate municipalities;
  - `distance_unit` (`km`) and `no_road_value` (`99999`, the value of pairs
    without a road route).

  Several stores may share a municipality. Store identifiers (`L001`,
  `R001`, ...) are generic and are the same in the three instances of a store
  set.
- `instances/<folder>/distances.csv.gz`: gzip-compressed CSV with the road
  distance, in kilometres rounded to
  the nearest integer, from each municipality that hosts a store (rows; first
  column) to each candidate municipality (columns; header). The distance
  between a store and a candidate is the entry of the store's municipality.
  In the dissertation, the same entry is used for both legs: from a rental store to a
  facility and from a facility to a resale store. Road distances are not
  exactly symmetric; the two directions differ by a few kilometres.

- `distances/road_osrm.npz` and `distances/straight_line_haversine.npz`:
  distances between all pairs of the 5,565 municipalities, by road and along
  the great circle. Each file is a NumPy archive with two arrays: `ids`, the
  municipality identifiers, and `distances`, a square matrix of integers in
  kilometres in which `distances[i, j]` goes from `ids[i]` to `ids[j]`. The
  distance file of every instance is a block of `road_osrm.npz`. The
  straight-line matrix is not used in the dissertation; it is the matrix of the
  earlier study on which the dissertation builds.

### Notes on the distance matrices

- **Pairs without a road route.** Twelve municipalities of the Amazon region
  have no road route to most stores; none of them hosts a store, and they are
  candidates only in instances 8 (seven of them) and 9 (all twelve). Pairs
  for which the distance computation found no route have the value `99999`,
  which acts as a prohibitive distance. In the experiments, some of these
  pairs had the value `5000`
  instead; no reported solution and no lower bound uses any of these entries
  in the cheapest path between a rental and a resale store, so the published
  values reproduce every reported result. The replacement is restricted to the
  rows and columns of the twelve municipalities, because `5000` is also the
  actual road distance of a few hundred other pairs.
- **Rows of the North region.** In instances 7 to 9, the rows of 18 store
  municipalities of the North region of Brazil (states RO, AC, AM, RR, PA, AP
  and TO, all store municipalities of the region except Palmas) were computed
  in a separate run of the distance computation. Some of them have finite
  distances to four of the twelve municipalities above, and the difference
  between the two directions
  of a pair is larger when one of its municipalities is in the North region:
  up to 974 km, against at most 241 km (and at most 30 km for 99% of the pairs)
  between store municipalities outside the North region.

## Reading an instance (Python, standard library only)

Run from the `data` folder:

```python
import csv, gzip, json

def load(folder):
    inst = json.load(open(f"instances/{folder}/instance.json", encoding="utf-8"))
    with gzip.open(f"instances/{folder}/distances.csv.gz", "rt", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    cand = [int(c) for c in rows[0][1:]]
    dist = {int(r[0]): dict(zip(cand, map(int, r[1:]))) for r in rows[1:]}
    return inst, dist

inst, dist = load("inst01_17_same_cities")
l = inst["rental_stores"][0]
r = inst["resale_stores"][0]
i = inst["candidates"][0]
cost = dist[l["municipality"]][i] + dist[r["municipality"]][i]  # rental -> facility -> resale
```

The nationwide matrices are read with NumPy:

```python
import numpy as np

road = np.load("distances/road_osrm.npz")
row = {int(m): i for i, m in enumerate(road["ids"])}
km = road["distances"][row[12202], row[12222]]  # from municipality 12202 to 12222
```

## Data sources

- Store locations: public website of a Brazilian car rental company. Supplies
  and demands are not public; they were assigned manually so that they add up
  to a planned total: cities with larger populations and state capitals
  received more vehicles, and tourist cities with up to 200 thousand
  inhabitants received more vehicles for rental and few for resale. No
  internal data of any company are used.
- Municipality names and coordinates: Brazilian Institute of Geography and
  Statistics (IBGE).
- Road distances: Open Source Routing Machine (OSRM) on OpenStreetMap data,
  © OpenStreetMap contributors.

## License

The dataset is released under the Open Database License (ODbL) v1.0, because
the distance matrices are derived from OpenStreetMap data. See
[`LICENSE-DATA`](../LICENSE-DATA) at the root of the repository.
