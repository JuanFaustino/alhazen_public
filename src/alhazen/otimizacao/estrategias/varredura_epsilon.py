"""Método exato: varredura ε-restrição sobre o número de instalações.

Para cada k da faixa pedida resolve o MILP com Σ Z_i = k (`ExatoEpsilon`) e, ao final, aplica
o filtro de dominância do domínio. Um k sem solução viável é registrado e pulado.
"""

from __future__ import annotations

import dataclasses
import importlib.metadata
import time
from collections.abc import Callable
from typing import Any

from alhazen.dominio.configuracao import ConfigExato, ConfigOtimizacao
from alhazen.dominio.entidades import Instancia, Resultado
from alhazen.dominio.erros import SemSolucaoError
from alhazen.dominio.modelo import filtrar_nao_dominados
from alhazen.otimizacao.estrategias.exato_epsilon import ExatoEpsilon

# Gravada nos metadados para distinguir resultados de formulações diferentes.
FORMULACAO = "milp-v1-igualdade-com-r51"
TAG = "exato_igualdade"


class VarreduraEpsilon:
    """Varre k em ordem crescente e devolve a fronteira não dominada (`FronteiraPort`)."""

    def __init__(self, config: ConfigExato | None = None) -> None:
        self._config = config or ConfigExato()
        self._k_sem_solucao: list[int] = []
        self._tempo_relogio_seg = 0.0
        self._k_varridos: tuple[int, int] | None = None
        self._k_resolvidos: list[int] = []
        self._interrompida_por_orcamento = False
        self._tempo_cpu_total_seg = 0.0
        self._tempo_sem_solucao_seg = 0.0

    def resolver(
        self,
        instancia: Instancia,
        *,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[Resultado]:
        ks = list(range(self._config.k_min, self._k_max(instancia) + 1))
        self._k_sem_solucao = []
        self._k_resolvidos = []
        self._interrompida_por_orcamento = False
        self._tempo_cpu_total_seg = 0.0
        self._tempo_sem_solucao_seg = 0.0
        self._k_varridos = (ks[0], ks[-1]) if ks else None

        inicio = time.perf_counter()
        pontos = self._varrer(instancia, ks, on_progress, inicio)
        self._tempo_relogio_seg = time.perf_counter() - inicio
        # O esforço soma todos os k resolvidos, inclusive os que o filtro de dominância
        # descarta a seguir e os que não renderam ponto.
        self._tempo_cpu_total_seg = (
            sum(p.tempo_execucao_seg or 0.0 for p in pontos) + self._tempo_sem_solucao_seg
        )
        return filtrar_nao_dominados(pontos)

    def tag(self) -> str:
        return TAG

    def descrever(self) -> dict[str, Any]:
        """Proveniência da última execução, para os metadados do experimento."""
        return {
            "nome": "exato_epsilon",
            "formulacao": FORMULACAO,
            "backend": f"gurobi {_versao('gurobipy')} / pyomo {_versao('pyomo')}",
            "config": dataclasses.asdict(self._config),
            "varredura": self.varredura(),
        }

    def varredura(self) -> dict[str, Any]:
        """O que a varredura cobriu: distingue "a fronteira termina aqui" de "parou aqui"."""
        resolvidos = sorted(self._k_resolvidos)
        return {
            "k_min": self._k_varridos[0] if self._k_varridos else self._config.k_min,
            "k_max": self._k_varridos[1] if self._k_varridos else self._config.k_max,
            "k_sem_solucao": list(self._k_sem_solucao),
            "k_resolvidos": len(resolvidos),
            "k_maior_resolvido": resolvidos[-1] if resolvidos else None,
            "interrompida_por_orcamento": self._interrompida_por_orcamento,
            "tempo_relogio_seg": self._tempo_relogio_seg,
            "tempo_cpu_total_seg": self._tempo_cpu_total_seg,
            "threads_por_solve": self._config.threads_por_solve,
        }

    def _restante(self, inicio: float) -> float | None:
        """Segundos que sobram do orçamento total; `None` quando não há orçamento."""
        if self._config.tempo_limite_total_seg is None:
            return None
        return self._config.tempo_limite_total_seg - (time.perf_counter() - inicio)

    def _k_max(self, instancia: Instancia) -> int:
        if self._config.k_max is not None:
            return self._config.k_max
        return len(instancia.candidatas)

    def _config_ponto(self, k: int) -> ConfigOtimizacao:
        return ConfigOtimizacao(
            num_instalacoes=k,
            mip_gap=self._config.mip_gap,
            tempo_limite_seg=self._config.tempo_limite_seg,
            semente=self._config.semente,
        )

    def _varrer(
        self,
        instancia: Instancia,
        ks: list[int],
        on_progress: Callable[[int, int], None] | None,
        inicio: float,
    ) -> list[Resultado]:
        otimizador = ExatoEpsilon(threads=self._config.threads_por_solve)
        pontos: list[Resultado] = []
        try:
            for feito, k in enumerate(ks, start=1):
                restante = self._restante(inicio)
                if restante is not None and restante <= 0:
                    self._interrompida_por_orcamento = True
                    break
                try:
                    pontos.append(otimizador.otimizar(instancia, self._config_ponto(k)))
                except SemSolucaoError as erro:
                    self._k_sem_solucao.append(k)
                    self._tempo_sem_solucao_seg += erro.tempo_seg
                self._k_resolvidos.append(k)
                if on_progress is not None:
                    on_progress(feito, len(ks))
        finally:
            otimizador.fechar()
        return pontos


def _versao(pacote: str) -> str:
    try:
        return importlib.metadata.version(pacote)
    except importlib.metadata.PackageNotFoundError:
        return "desconhecido"
