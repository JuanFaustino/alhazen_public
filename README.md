# Location of inspection facilities for car rental fleet renewal

Supplementary material of the master's dissertation *Exact and Evolutionary
Multi-Objective Location of Inspection Facilities for Car Rental Fleet Renewal*,
by Juan de Souza Faustino, supervised by Prof. Dr. Flávio Vinícius Cruzeiro
Martins (Graduate Program in Mathematical and Computational Modeling,
Universidade Federal de Ciência e Inovação de Minas Gerais, Belo Horizonte, 2026).

The dissertation locates the facilities where vehicles leaving a rental fleet
are inspected before resale, minimising the transportation cost and the number
of facilities. It compares an exact ε-constraint method with an NSGA-II that
evaluates each set of facilities exactly by a transportation problem, on nine
instances of increasing size.

## Contents

| Folder | Contents |
|---|---|
| [`src/`](src/) | Source code of the model and of the two methods |
| [`data/`](data/) | The nine instances, the table of Brazilian municipalities and the nationwide distance matrices |
| [`results/`](results/) | Fronts of the exact method and of each NSGA-II run, run records, convergence histories and lower bounds |
| [`figures/`](figures/) | The series plotted in the figures of the results chapter |
| [`reports/`](reports/) | Interactive HTML reports of the fronts and solutions of each instance |

Each folder has its own README describing the files and their formats. All
identifiers of municipalities refer to [`data/municipalities.csv`](data/municipalities.csv).

## Running the code

Python 3.11 or later is required.

```
pip install -e .            # NSGA-II with the open-source LP solver
pip install -e .[exact]     # adds Pyomo and Gurobi for the exact method
```

```
python -m alhazen.resolver data/instances/inst01_17_same_cities nsga2 --semente 1
python -m alhazen.resolver data/instances/inst01_17_same_cities exato
```

The command prints the front as CSV (`k`, `cost`, `status`, `gap`,
`facilities`). `python -m alhazen.resolver -h` lists the options. The exact
method and the option `--avaliador gurobi` require a Gurobi licence. See
[`src/README.md`](src/README.md) for the structure of the code and for the
settings used in the dissertation.

## Versions

Each version of this repository corresponds to a publication and is identified
by a tag.

| Tag | Corresponds to |
|---|---|
| `v1.0-dissertation` | The master's dissertation |

## License

- Source code (`src/`): MIT License, see [`LICENSE`](LICENSE).
- Data, results, figure series and reports (`data/`, `results/`, `figures/`,
  `reports/`): Open Database License (ODbL) v1.0, because the distance
  matrices, and the results computed from them, are derived from OpenStreetMap
  data. See [`LICENSE-DATA`](LICENSE-DATA).

## Citation

Part of this work was accepted for the International Conference on Evolutionary
Multi-Criterion Optimization (EMO 2027):

> Faustino, J. S.; Martins, F. V. C.; Wanner, E. *Exact and evolutionary
> multi-objective location of inspection facilities for car rental fleet
> renewal*. EMO 2027, Lecture Notes in Computer Science (to appear).

The citation of the dissertation will be added after the defense.
