# Figure data

Data behind the figures of the results chapter of the dissertation. Figures
that plot fronts read the files of [`../results/`](../results/) directly; the
other series are given here.

| Figure (caption) | Data |
|---|---|
| Optimal fronts of instances 1–6 | `../results/exact/`, rows with `nondominated` = 1 |
| Solution fronts for instances 7–9 | `../results/exact/` and `../results/nsga2/<instance>_combined.csv` |
| Hypervolume of the five NSGA-II runs over the computational budget | `hypervolume.csv`, `hypervolume_summary.csv` |
| NSGA-II progress on instances 8 and 9 | `hypervolume.csv`, `coverage.csv`, `hypervolume_summary.csv` |
| Effort of the exact method by number of facilities | `../results/exact/`: `time_s` (instance 7) and `gap` (instances 8 and 9) |
| Optimal configurations of instance 6 with three and eight facilities | `map_instance6.csv` and `../data/` |

## `hypervolume.csv` and `coverage.csv`

One row each time the external archive of a run improves.

| Column | Meaning |
|---|---|
| `instance`, `run` | Instance number and run (run `r` uses seed `r`) |
| `generation` | Generation at which the archive improved |
| `budget_fraction` | Fraction of the budget used: elapsed time over the time limit on instances 1–4 and 7; evaluations over the evaluation budget on instances 5, 6, 8 and 9, for all five runs, including the time-limited run 1 that determined that budget (see `../results/nsga2/runs.csv`) |
| `hypervolume` | Hypervolume of the non-dominated sets of the archive |
| `points_reached_pct` | Percentage of the points `(k, c)` of the exact-method front for which the archive holds a set with at most `k` selected facilities and a cost of at most `1.05 c` (instances 7 to 9) |

Hypervolume is computed in the normalised objective space. For each instance,
both objectives are scaled to [0, 1] by the minimum and maximum of `k` and of
`cost` over the union of the exact-method front and the combined NSGA-II front
(`k_min`, `k_max`, `cost_min`, `cost_max` in `hypervolume_summary.csv`); the
reference point is (1.1, 1.1), and the area is divided by that of the
reference box (1.21). Values are therefore comparable within an instance, but
not across instances.

## `hypervolume_summary.csv`

One row per instance: the normalisation bounds, the hypervolume of the
exact-method front, the slowest run (the last run to reach that hypervolume,
or the run closest to it when no run reaches it), the fraction of the budget at
which it does so (empty when it is not reached) and, for instances 7 to 9, the
largest fraction of the budget at which a run reaches every exact-method point
within the 5% tolerance.

## `map_instance6.csv`

Flows of the optimal solutions of instance 6 with `k` = 3 and `k` = 8: number
of vehicles sent from each rental store to a facility and from a facility to
each resale store. Store identifiers (`L001`, `R001`, ...) are those of
`../data/instances/inst06_38_state/instance.json`.
