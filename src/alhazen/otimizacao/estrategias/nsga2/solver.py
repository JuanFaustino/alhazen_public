"""NSGA-II sobre conjuntos de instalações, com avaliação exata por programação linear.

A busca usa `|S|` como segundo objetivo, que é só uma cota superior: uma cidade aberta pode
não receber fluxo. Por isso os pontos finais passam por duas correções, nesta ordem:

1. o número de instalações é recalculado a partir do fluxo ótimo;
2. o filtro de dominância do domínio é aplicado, porque a correção pode empatar dois pontos.
"""

from __future__ import annotations

import dataclasses
import importlib.metadata
import time
from collections.abc import Callable
from typing import Any

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.pntx import TwoPointCrossover
from pymoo.operators.mutation.bitflip import BitflipMutation
from pymoo.optimize import minimize

from alhazen.dominio.configuracao import ConfigNsga2
from alhazen.dominio.entidades import Instancia, Resultado
from alhazen.dominio.enums import StatusSolucao
from alhazen.dominio.modelo import filtrar_nao_dominados
from alhazen.dominio.trajetoria import Trajetoria, custos_em_delta
from alhazen.otimizacao.avaliadores.resolvedores import ResolvedorGurobi
from alhazen.otimizacao.avaliadores.transporte import AvaliadorTransporte, preparar_matrizes
from alhazen.otimizacao.estrategias.nsga2.amostragem import AmostragemPorCardinalidade
from alhazen.otimizacao.estrategias.nsga2.arquivo import (
    ArquivoPorCardinalidade,
    RegistrarNoArquivo,
)
from alhazen.otimizacao.estrategias.nsga2.mutacao import MutacaoPorMovimentos
from alhazen.otimizacao.estrategias.nsga2.parada import ParadaNsga2
from alhazen.otimizacao.estrategias.nsga2.problema import ProblemaLocalizacao, colunas_de_bits

FORMULACAO = "nsga2-binario-sobre-aberturas"
TAG = "nsga2"


class SolverNsga2:
    """Devolve a fronteira não dominada de uma execução do NSGA-II (`FronteiraPort`)."""

    def __init__(
        self,
        config: ConfigNsga2 | None = None,
        avaliador: AvaliadorTransporte | None = None,
    ) -> None:
        self._config = config or ConfigNsga2()
        self._avaliador_injetado = avaliador
        self._tempo_relogio_seg = 0.0
        self._tempo_partida_seg = 0.0
        self._tempo_ga_seg = 0.0
        self._geracoes = 0
        self._avaliacoes = 0
        self._tamanho_arquivo = 0
        self._metricas_cache: dict[str, Any] = {}
        self._operadores: dict[str, Any] = {}
        self._mutacao: Any = None
        self._trajetoria = Trajetoria()
        self._parada_alcancada: dict[str, Any] = {}

    def tag(self) -> str:
        semente = self._config.semente
        return TAG if semente is None else f"{TAG}_s{semente:02d}"

    def resolver(
        self,
        instancia: Instancia,
        *,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[Resultado]:
        # O relógio inclui a montagem do avaliador (matrizes e ambiente do LP), como na
        # varredura exata, para que os tempos dos dois métodos sejam comparáveis.
        inicio = time.perf_counter()

        # Um avaliador injetado pertence a quem o injetou e não é fechado aqui.
        proprio = self._avaliador_injetado is None
        avaliador = self._avaliador_injetado or self._montar_avaliador(instancia)
        self._tempo_partida_seg = time.perf_counter() - inicio
        try:
            return self._executar(instancia, avaliador, on_progress, inicio)
        finally:
            if proprio:
                avaliador.fechar()

    def trajetoria(self) -> Trajetoria:
        """Curva de convergência da última execução."""
        return self._trajetoria

    def descrever(self) -> dict[str, Any]:
        """Proveniência da última execução, para os metadados do experimento."""
        marcos = self._trajetoria.marcos()
        return {
            "nome": TAG,
            "formulacao": FORMULACAO,
            "backend": f"pymoo {_versao('pymoo')} / lp {self._config.avaliador}",
            "config": dataclasses.asdict(self._config),
            "execucao": {
                "tempo_relogio_seg": self._tempo_relogio_seg,
                # Em um só processo, o relógio é o esforço de processador.
                "tempo_cpu_total_seg": self._tempo_relogio_seg,
                "tempo_partida_seg": self._tempo_partida_seg,
                "tempo_ga_seg": self._tempo_ga_seg,
                "geracoes_executadas": self._geracoes,
                "avaliacoes": self._avaliacoes,
                "operadores": {
                    **self._operadores,
                    **(self._mutacao.metricas() if hasattr(self._mutacao, "metricas") else {}),
                },
                "cardinalidades_no_arquivo": self._tamanho_arquivo,
                "parada": dict(self._parada_alcancada),
                "cache": self._metricas_cache,
                # Só as gerações em que algo melhorou, e em cada uma só os custos que mudaram.
                "convergencia": [
                    {
                        "geracao": foto.iteracao,
                        "tempo_seg": round(foto.tempo_seg, 3),
                        "avaliacoes": foto.avaliacoes,
                        "custos": {str(k): c for k, c in mudou},
                    }
                    for foto, mudou in zip(marcos, custos_em_delta(marcos), strict=True)
                ],
            },
        }

    def _montar_avaliador(self, instancia: Instancia) -> AvaliadorTransporte:
        matrizes = preparar_matrizes(instancia)
        resolvedor = (
            ResolvedorGurobi(matrizes.ofertas, matrizes.demandas)
            if self._config.avaliador == "gurobi"
            else None
        )
        return AvaliadorTransporte(matrizes, resolvedor, memoizar=self._config.memoizar)

    def _executar(
        self,
        instancia: Instancia,
        avaliador: AvaliadorTransporte,
        on_progress: Callable[[int, int], None] | None,
        inicio: float,
    ) -> list[Resultado]:
        candidatos = self._evoluir(self._criar_problema(avaliador), avaliador, inicio)
        pontos = self._traduzir(candidatos, avaliador)

        self._tempo_relogio_seg = time.perf_counter() - inicio
        self._metricas_cache = avaliador.metricas()
        self._avaliacoes = self._metricas_cache["acertos"] + self._metricas_cache["erros"]
        if on_progress is not None:
            on_progress(1, 1)
        return filtrar_nao_dominados(pontos)

    def _criar_problema(self, avaliador: AvaliadorTransporte) -> Any:
        return ProblemaLocalizacao(avaliador)

    def _evoluir(
        self, problema: Any, avaliador: AvaliadorTransporte, inicio: float
    ) -> list[np.ndarray]:
        """Roda o NSGA-II e devolve os conjuntos da população final e do arquivo externo."""
        arquivo = ArquivoPorCardinalidade()
        apos_partida = time.perf_counter()
        contar = self._contador_de_avaliacoes(avaliador)
        registrador = self._criar_registrador(arquivo, inicio, contar)
        parada = self._parada(arquivo, inicio, contar)
        resultado = minimize(
            problema,
            self._algoritmo(problema.n_var),
            parada,
            seed=self._config.semente,
            callback=registrador,
            verbose=False,
            save_history=False,
            # Por padrão o pymoo copia o critério de parada, e a cópia observaria um clone
            # congelado do arquivo: a estagnação dispararia sempre no mesmo ponto.
            copy_termination=False,
        )
        self._tempo_ga_seg = time.perf_counter() - apos_partida
        self._parada_alcancada = parada.descrever()
        self._trajetoria = registrador.trajetoria()
        self._geracoes = int(resultado.algorithm.n_gen or 0)
        # O pymoo copia o algoritmo: o operador que rodou é o de `resultado.algorithm`.
        self._mutacao = resultado.algorithm.mating.mutation
        self._tamanho_arquivo = len(arquivo)
        return self._conjuntos_finais(resultado) + arquivo.conjuntos()

    def _criar_registrador(
        self,
        arquivo: ArquivoPorCardinalidade,
        inicio: float,
        contar_avaliacoes: Callable[[], int],
    ) -> RegistrarNoArquivo:
        return RegistrarNoArquivo(arquivo, inicio=inicio, contar_avaliacoes=contar_avaliacoes)

    def _contador_de_avaliacoes(self, avaliador: AvaliadorTransporte) -> Callable[[], int]:
        return lambda: avaliador.avaliacoes_calculadas

    def _parada(
        self,
        arquivo: ArquivoPorCardinalidade,
        inicio: float,
        contar_avaliacoes: Callable[[], int],
    ) -> ParadaNsga2:
        return ParadaNsga2(
            arquivo,
            geracoes=self._config.geracoes,
            tempo_limite_seg=self._config.tempo_limite_seg,
            geracoes_sem_melhora=self._config.geracoes_sem_melhora,
            avaliacoes=self._config.max_avaliacoes,
            contar_avaliacoes=contar_avaliacoes,
            inicio=inicio,
        )

    def _algoritmo(self, n_var: int) -> Any:
        """Monta o NSGA-II do pymoo e registra os operadores com os valores resolvidos.

        No pymoo, `prob` é a chance de o indivíduo sofrer mutação e `prob_var` a de cada bit
        virar. As duas se multiplicam, então a taxa por bit vai em `prob_var`.
        """
        por_bit = self._config.prob_mutacao
        if por_bit is None:
            por_bit = 1.0 / n_var
        movimentos = self._config.mutacao == "movimentos"
        self._mutacao = (
            MutacaoPorMovimentos(
                prob=self._config.prob_mutacao_individuo,
                prob_movimentos=self._config.prob_movimentos,
                passo=self._config.passo_mutacao,
            )
            if movimentos
            else BitflipMutation(prob=self._config.prob_mutacao_individuo, prob_var=por_bit)
        )
        self._operadores = {
            "sorteio_inicial": f"cardinalidade ≤ {self._config.k_max}",
            "cruzamento": "dois pontos",
            "prob_cruzamento": self._config.prob_cruzamento,
            "mutacao": "movimentos" if movimentos else "bit-flip",
            "prob_mutacao_individuo": self._config.prob_mutacao_individuo,
            "n_var": n_var,
        }
        if movimentos:
            self._operadores["prob_movimentos"] = dict(
                zip(("insercao", "retirada", "troca"), self._mutacao.prob_movimentos, strict=True)
            )
            self._operadores["passo_mutacao"] = self._config.passo_mutacao
        else:
            self._operadores["prob_mutacao_por_bit"] = por_bit
        return NSGA2(
            pop_size=self._config.tamanho_populacao,
            sampling=AmostragemPorCardinalidade(k_max=self._config.k_max),
            crossover=TwoPointCrossover(prob=self._config.prob_cruzamento),
            mutation=self._mutacao,
            eliminate_duplicates=True,
        )

    @staticmethod
    def _conjuntos_finais(resultado: Any) -> list[np.ndarray]:
        if resultado.X is None:
            return []
        return [
            colunas_de_bits(np.asarray(bits, dtype=bool))
            for bits in np.atleast_2d(resultado.X)
        ]

    def _traduzir(
        self, candidatos: list[np.ndarray], avaliador: AvaliadorTransporte
    ) -> list[Resultado]:
        """Converte conjuntos em `Resultado`, com o número de instalações medido do fluxo."""
        pontos: list[Resultado] = []
        vistos: set[bytes] = set()
        for colunas in candidatos:
            if colunas.size == 0:
                continue
            chave = np.sort(colunas).astype(np.int32).tobytes()
            if chave in vistos:
                continue
            vistos.add(chave)
            avaliacao = avaliador.avaliar(colunas)
            pontos.append(
                Resultado(
                    custo_logistico=avaliacao.custo,
                    num_instalacoes=len(avaliacao.instalacoes_usadas),
                    instalacoes_abertas=avaliacao.instalacoes_usadas,
                    tempo_execucao_seg=self._tempo_por_ponto(
                        self._tempo_relogio_seg, len(candidatos)
                    ),
                    gap=None,
                    status=StatusSolucao.HEURISTICO,
                    alocacoes=avaliacao.alocacoes,
                )
            )
        return pontos

    @staticmethod
    def _tempo_por_ponto(total: float, quantidade: int) -> float:
        return total / max(quantidade, 1)


def _versao(pacote: str) -> str:
    try:
        return importlib.metadata.version(pacote)
    except importlib.metadata.PackageNotFoundError:
        return "desconhecido"
