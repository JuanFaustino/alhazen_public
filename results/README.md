# Results

Results of the two methods compared in the dissertation, for the nine instances
of [`../data/`](../data/). File names start with the instance folder name
(`inst01_17_same_cities`, ..., `inst09_369_country`).

Conventions used in every file:

- `k` is the number of facilities that carry flow in the solution;
- `cost` is the total transportation cost. With one cost unit per kilometre,
  it is the sum, over all vehicles, of the road distance from the rental store
  to the facility and from the facility to the resale store;
- `facilities` lists the identifiers of the municipalities that host a
  facility, separated by `;` (see [`../data/municipalities.csv`](../data/municipalities.csv)).

## `exact/`

One file per instance, with one row per subproblem P(k) solved by the
ε-constraint sweep, which fixes the number of facilities at `k` and minimises
the transportation cost with Gurobi on a single thread.

| Column | Meaning |
|---|---|
| `k`, `cost`, `facilities` | Best solution returned for P(k) |
| `status` | `optimal` when the solver proved optimality; `feasible` otherwise |
| `gap` | Relative optimality gap reported by the solver (0 when optimal) |
| `time_s` | Solution time of P(k), in seconds |
| `nondominated` | 1 if the point belongs to the front of the method, 0 if another point with fewer facilities has a lower or equal cost |

## `nsga2/`

Five independent runs of NSGA-II per instance; run `r` uses the random seed `r`.

- `<instance>_run<r>.csv`: final front of run `r` (`k`, `cost`, `facilities`).
- `<instance>_combined.csv`: non-dominated union of the five final fronts; the
  column `run` gives the run that found the point (the lowest-numbered one in
  case of ties).
- `runs.csv`: one row per run.

| Column of `runs.csv` | Meaning |
|---|---|
| `instance`, `run` | Instance number (1 to 9) and run |
| `budget_type`, `budget` | `time_s` (seconds) or `evaluations` (number of transportation problems solved) |
| `stopped_by` | `time` or `evaluations`; no run stopped for any other reason |
| `generations` | Generations completed |
| `evaluations` | Transportation problems solved; evaluations served from the cache are not counted |
| `wall_time_s` | Elapsed time of the run, in seconds |

Runs 2 to 5 of instance 8 were executed concurrently. Their budget is a number
of evaluations, so their results do not depend on the load of the machine, but
their elapsed time is longer than that of a run executed alone.

## `convergence/`

One file per run, `<instance>_run<r>.csv`, with the history of the external
archive, which keeps the lowest-cost facility set evaluated for each number of
selected facilities.

| Column | Meaning |
|---|---|
| `generation` | Generation at which the archive improved |
| `time_s` | Elapsed time of the run at the end of that generation |
| `evaluations` | Transportation problems solved up to that generation (empty when not recorded) |
| `selected` | Number of selected facilities, before the facilities without flow are discarded |
| `cost` | New lowest cost for that number of selected facilities |

Only improvements are listed; the rows of the first generation give the whole
initial archive. The archive at generation `g` is obtained by taking, for each
value of `selected`, the lowest `cost` among the rows with `generation` ≤ `g`.

## `lower_bounds.csv`

The lower bound F(I) of each instance: the optimal transportation cost when
every candidate municipality hosts a facility.
