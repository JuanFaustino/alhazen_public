"""Critério de parada do NSGA-II, que registra qual condição o interrompeu.

Quatro condições podem parar a busca: gerações, tempo, estagnação e avaliações calculadas.
O motivo fica gravado porque muda a leitura do resultado: uma execução que parou por
estagnação convergiu, e uma que parou por tempo foi interrompida.

Uma geração melhora quando o arquivo externo melhora: algum custo por cardinalidade cai ou
aparece uma cardinalidade nova. O pymoo atualiza a parada antes de alimentar o arquivo, então
a estagnação é detectada com uma geração de atraso.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from pymoo.core.termination import Termination

from alhazen.otimizacao.estrategias.nsga2.arquivo import ArquivoPorCardinalidade

MOTIVO_GERACOES = "geracoes"
MOTIVO_TEMPO = "tempo_limite"
MOTIVO_ESTAGNACAO = "estagnacao"
MOTIVO_AVALIACOES = "avaliacoes"


class ParadaNsga2(Termination):  # type: ignore[misc]  # pymoo não publica stubs
    """Para na primeira condição atingida e guarda o motivo."""

    def __init__(
        self,
        arquivo: ArquivoPorCardinalidade,
        *,
        geracoes: int | None = None,
        tempo_limite_seg: float | None = None,
        geracoes_sem_melhora: int | None = None,
        avaliacoes: int | None = None,
        contar_avaliacoes: Callable[[], int] | None = None,
        inicio: float | None = None,
    ) -> None:
        if geracoes is None and tempo_limite_seg is None:
            # Estagnação e avaliações não garantem parada: a busca pode melhorar um pouco a
            # cada geração, e uma população convergida gera duplicatas que não são avaliadas.
            raise ValueError(
                "Defina `geracoes` ou `tempo_limite_seg`: estagnação sozinha não garante parada."
            )
        if avaliacoes is not None and contar_avaliacoes is None:
            raise ValueError("`avaliacoes` exige `contar_avaliacoes` para saber quantas já foram.")
        super().__init__()
        self._arquivo = arquivo
        self._geracoes = geracoes
        self._tempo_limite_seg = tempo_limite_seg
        self._geracoes_sem_melhora = geracoes_sem_melhora
        self._avaliacoes = avaliacoes
        self._contar_avaliacoes = contar_avaliacoes
        self._inicio = time.perf_counter() if inicio is None else inicio

        self._ultimo_arquivo: tuple[tuple[int, float], ...] | None = None
        self._sem_melhora = 0
        self.motivo: str | None = None

    def _update(self, algorithm: Any) -> float:
        self._contar_estagnacao()
        progressos = {
            MOTIVO_GERACOES: self._fracao(self._geracao(algorithm), self._geracoes),
            MOTIVO_TEMPO: self._fracao(
                time.perf_counter() - self._inicio, self._tempo_limite_seg
            ),
            MOTIVO_ESTAGNACAO: self._fracao(self._sem_melhora, self._geracoes_sem_melhora),
            MOTIVO_AVALIACOES: self._fracao(self.avaliacoes_feitas, self._avaliacoes),
        }
        motivo, progresso = max(progressos.items(), key=lambda par: par[1])
        if progresso >= 1.0 and self.motivo is None:
            self.motivo = motivo
        return progresso

    def _contar_estagnacao(self) -> None:
        atual = self._arquivo.custos()
        if self._ultimo_arquivo is not None and atual == self._ultimo_arquivo:
            self._sem_melhora += 1
        else:
            self._sem_melhora = 0
        self._ultimo_arquivo = atual

    @property
    def avaliacoes_feitas(self) -> int:
        return 0 if self._contar_avaliacoes is None else self._contar_avaliacoes()

    @property
    def geracoes_sem_melhora_final(self) -> int:
        return self._sem_melhora

    @staticmethod
    def _geracao(algorithm: Any) -> int:
        return int(getattr(algorithm, "n_gen", 0) or 0)

    @staticmethod
    def _fracao(feito: float, limite: float | int | None) -> float:
        """Progresso rumo a um limite; zero quando a condição está desligada."""
        if not limite:
            return 0.0
        return min(1.0, feito / limite)

    def descrever(self) -> dict[str, Any]:
        return {
            "geracoes": self._geracoes,
            "tempo_limite_seg": self._tempo_limite_seg,
            "geracoes_sem_melhora": self._geracoes_sem_melhora,
            "avaliacoes": self._avaliacoes,
            "avaliacoes_ao_parar": self.avaliacoes_feitas,
            "motivo": self.motivo,
            "geracoes_sem_melhora_ao_parar": self._sem_melhora,
        }
