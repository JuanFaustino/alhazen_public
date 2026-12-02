"""Subproblema da ε-restrição: resolve o MILP para um k, com Pyomo e Gurobi."""

from __future__ import annotations

import gc
import time

import pyomo.environ as pyo
from pyomo.contrib.appsi.solvers import Gurobi

from alhazen.dominio.configuracao import ConfigOtimizacao
from alhazen.dominio.entidades import Arco, Instancia, Resultado
from alhazen.dominio.enums import StatusSolucao
from alhazen.dominio.erros import SemSolucaoError
from alhazen.dominio.modelo import instalacoes_com_fluxo, lojas
from alhazen.otimizacao.modelo_milp import construir_modelo


class ExatoEpsilon:
    """Resolve um subproblema por valor de k (`OtimizadorPort`).

    O ambiente Gurobi é criado uma vez e reaproveitado entre os k.
    """

    def __init__(self, threads: int | None = None) -> None:
        self._threads = threads
        self._solver: Gurobi | None = None

    def _solver_gurobi(self) -> Gurobi:
        if self._solver is None:
            solver = Gurobi()
            # Com k inviável, carregar a solução automaticamente levantaria erro no solve.
            solver.config.load_solution = False
            if self._threads is not None:
                solver.gurobi_options["Threads"] = self._threads
            self._solver = solver
        return self._solver

    def otimizar(self, instancia: Instancia, config: ConfigOtimizacao) -> Resultado:
        # O tempo medido inclui a montagem do modelo, que é parte do custo de cada k.
        inicio = time.perf_counter()
        modelo = construir_modelo(instancia, config.num_instalacoes)

        solver = self._solver_gurobi()
        if config.mip_gap is not None:
            solver.config.mip_gap = config.mip_gap
        if config.tempo_limite_seg is not None:
            solver.config.time_limit = config.tempo_limite_seg

        resultado = solver.solve(modelo)
        tempo = time.perf_counter() - inicio

        # Sem solução viável (inviável, ou tempo-limite sem incumbente) não há ponto. Com
        # solução viável não provada ótima, o ponto é devolvido com o gap.
        if resultado.best_feasible_objective is None:
            raise SemSolucaoError(
                f"k={config.num_instalacoes}: sem solução viável "
                f"({resultado.termination_condition}).",
                tempo_seg=tempo,
            )

        solver.load_vars()
        return self._extrair(instancia, modelo, resultado, tempo)

    @staticmethod
    def _extrair(
        instancia: Instancia, modelo: pyo.ConcreteModel, resultado: object, tempo: float
    ) -> Resultado:
        custo = float(pyo.value(modelo.custo_logistico))
        ordem = lojas(instancia)  # a ordem posicional que `modelo.L` indexa
        alocacoes = tuple(
            Arco(loja=ordem[i].codigo, instalacao=int(ic), fluxo=fluxo)
            for i in modelo.L
            for ic in modelo.IC
            if (fluxo := int(round(pyo.value(modelo.f[i, ic])))) > 0
        )
        # O número de instalações vem do fluxo, e não de Z, como no método evolutivo.
        abertas = instalacoes_com_fluxo(alocacoes)

        obj = getattr(resultado, "best_feasible_objective", None)
        bound = getattr(resultado, "best_objective_bound", None)
        gap = 0.0
        if obj is not None and bound is not None and float(obj) != 0.0:
            gap = abs(float(obj) - float(bound)) / abs(float(obj))

        return Resultado(
            custo_logistico=custo,
            num_instalacoes=len(abertas),
            instalacoes_abertas=abertas,
            tempo_execucao_seg=tempo,
            gap=gap,
            status=StatusSolucao.OTIMO if gap == 0.0 else StatusSolucao.INCUMBENTE,
            alocacoes=alocacoes,
        )

    def fechar(self) -> None:
        """Libera o ambiente Gurobi. Não faz nada se nenhum ambiente foi criado."""
        if self._solver is None:
            return
        modelo_interno = getattr(self._solver, "_solver_model", None)
        if modelo_interno is not None:
            try:
                modelo_interno.dispose()
            except Exception:  # noqa: BLE001
                pass
        self._solver = None
        gc.collect()
        try:
            import gurobipy as gp

            gp.disposeDefaultEnv()
        except Exception:  # noqa: BLE001
            pass
