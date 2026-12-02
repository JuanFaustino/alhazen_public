"""Resolve uma instância com o método exato ou com o NSGA-II e imprime a fronteira.

Exemplos:

    python -m alhazen.resolver data/instances/inst01_17_same_cities nsga2 --semente 1
    python -m alhazen.resolver data/instances/inst01_17_same_cities exato --k-max 11

A saída é um CSV com o número de instalações, o custo e os municípios escolhidos.
"""

from __future__ import annotations

import argparse
import csv
import sys

from alhazen.dominio.configuracao import ConfigExato, ConfigNsga2
from alhazen.dominio.contratos import FronteiraPort
from alhazen.dominio.modelo import verificar_instancia, verificar_solucao
from alhazen.infra.repositorios.instancia_publica import carregar_instancia


def _argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("instancia", help="pasta da instância")
    parser.add_argument("metodo", choices=("exato", "nsga2"))
    parser.add_argument("--k-max", type=int, help="maior k varrido (exato) ou sorteado (nsga2)")
    parser.add_argument("--tempo-limite-seg", type=float, help="por subproblema (exato) ou total")
    parser.add_argument("--tempo-total-seg", type=float, help="exato: da varredura inteira")
    parser.add_argument("--semente", type=int)
    parser.add_argument("--populacao", type=int, default=100)
    parser.add_argument("--geracoes", type=int, default=200)
    parser.add_argument("--max-avaliacoes", type=int)
    parser.add_argument("--mutacao", choices=("movimentos", "bitflip"), default="movimentos")
    parser.add_argument("--prob-mutacao", type=float, default=0.1, help="por indivíduo")
    parser.add_argument("--avaliador", choices=("scipy", "gurobi"), default="scipy")
    return parser.parse_args()


def _montar_solver(args: argparse.Namespace) -> FronteiraPort:
    if args.metodo == "exato":
        from alhazen.otimizacao.estrategias.varredura_epsilon import VarreduraEpsilon

        return VarreduraEpsilon(
            ConfigExato(
                k_max=args.k_max,
                tempo_limite_seg=args.tempo_limite_seg,
                tempo_limite_total_seg=args.tempo_total_seg,
                threads_por_solve=1,
                semente=args.semente,
            )
        )
    from alhazen.otimizacao.estrategias.nsga2.solver import SolverNsga2

    movimentos = args.mutacao == "movimentos"
    return SolverNsga2(
        ConfigNsga2(
            k_max=args.k_max or ConfigNsga2().k_max,
            tamanho_populacao=args.populacao,
            geracoes=args.geracoes,
            tempo_limite_seg=args.tempo_limite_seg,
            max_avaliacoes=args.max_avaliacoes,
            mutacao=args.mutacao,
            prob_mutacao_individuo=args.prob_mutacao if movimentos else 1.0,
            semente=args.semente,
            avaliador=args.avaliador,
        )
    )


def main() -> None:
    args = _argumentos()
    instancia = carregar_instancia(args.instancia)
    verificar_instancia(instancia)

    fronteira = _montar_solver(args).resolver(instancia)

    saida = csv.writer(sys.stdout, lineterminator="\n")
    saida.writerow(["k", "cost", "status", "gap", "facilities"])
    for ponto in fronteira:
        verificar_solucao(instancia, ponto)
        saida.writerow(
            [
                ponto.num_instalacoes,
                f"{ponto.custo_logistico:.6g}",
                ponto.status.value,
                "" if ponto.gap is None else f"{ponto.gap:.6g}",
                ";".join(str(i) for i in ponto.instalacoes_abertas),
            ]
        )


if __name__ == "__main__":
    main()
