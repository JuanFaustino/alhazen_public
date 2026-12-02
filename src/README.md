# Source code

Python implementation of the model and of the two methods compared in the
dissertation. Identifiers and comments are in Portuguese; the tables below map
the main names to the terms used in the text.

## Structure

| Module (`alhazen/`) | Contents |
|---|---|
| `dominio/modelo.py` | Problem definition: the two objectives, the feasibility check of a solution and the dominance filter |
| `dominio/entidades.py`, `dominio/configuracao.py` | Instance, solution and parameter types |
| `otimizacao/modelo_milp.py` | MILP formulation of the subproblem P(k), in Pyomo |
| `otimizacao/estrategias/exato_epsilon.py` | Solution of one subproblem P(k) with Gurobi |
| `otimizacao/estrategias/varredura_epsilon.py` | ε-constraint sweep over k and dominance filter |
| `otimizacao/avaliadores/transporte.py` | Exact evaluation of a facility set by a transportation linear program, with cache |
| `otimizacao/avaliadores/resolvedores.py` | LP solvers: SciPy/HiGHS, and Gurobi with a persistent model |
| `otimizacao/estrategias/nsga2/solver.py` | NSGA-II, recomputation of the number of facilities from the flow and dominance filter |
| `otimizacao/estrategias/nsga2/amostragem.py` | Initial population sampled by cardinality |
| `otimizacao/estrategias/nsga2/mutacao.py` | Set-based mutation: insertion, removal and swap |
| `otimizacao/estrategias/nsga2/arquivo.py` | External archive with the best facility set of each cardinality |
| `otimizacao/estrategias/nsga2/parada.py` | Stopping criteria: generations, time, stagnation and evaluations |
| `infra/repositorios/instancia_publica.py` | Reader of the instances in [`../data/`](../data/) |
| `resolver.py` | Command-line entry point |

## Glossary

| In the code | In the dissertation |
|---|---|
| `locadora`, `revenda`, `loja` | rental store, resale store, store |
| `candidata`, `instalação` | candidate city, inspection facility |
| `oferta`, `demanda` | supply, demand |
| `custo_logistico` | transportation cost |
| `num_instalacoes` | number of facilities |
| `fronteira` | front |
| `varredura` | sweep |
| `avaliador` | evaluator of a facility set |
| `arquivo` | external archive |
| `mutação por movimentos` | set-based mutation |
| `inserção`, `retirada`, `troca` | insertion, removal, swap |
| `semente` | random seed |
| `parada`, `estagnação` | stopping criterion, stagnation |

## Settings of the dissertation

Exact method: one Gurobi thread per subproblem (the entry point sets it). The
subproblems of instances 8 and 9 are limited to 300 s and 1,000 s
(`--tempo-limite-seg`) and the complete sweep to 5 h (`--tempo-total-seg 18000`).

NSGA-II: two-point crossover with probability 0.9 and set-based mutation with
probability 0.1 (defaults of the entry point), `--avaliador gurobi`, and

| Instances | `--populacao` | `--k-max` |
|---|---:|---:|
| 1 | 100 | 20 |
| 2 to 6 | 200 | 20 |
| 7 to 9 | 250 | 200 |

The budget of each run (`--tempo-limite-seg` or `--max-avaliacoes`, with
`--geracoes` large enough not to stop the run first) is listed in
[`../results/nsga2/runs.csv`](../results/nsga2/runs.csv); run `r` uses
`--semente r`. A budget in evaluations also needs a time limit, which acts
only as a safeguard.

The experiments were run with Python 3.14, NumPy 2.5.1, SciPy 1.17.1,
pymoo 0.6.1.6, Pyomo 6.10.1 and Gurobi 13.0.2. Runs limited by time depend on
the machine; runs limited by evaluations with the same seed and library
versions repeat the same search.

The code of the experimental campaigns (parallel execution, comparison
scripts and report generation) is not part of this repository.
