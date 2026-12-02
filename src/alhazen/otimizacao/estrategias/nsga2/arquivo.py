"""Arquivo externo: o melhor conjunto já visto para cada cardinalidade.

A população tem tamanho fixo, e um bom conjunto para certo k pode ser descartado pela seleção
quando a população deriva para outra região. O arquivo guarda esses pontos fora dela, com no
máximo uma entrada por cardinalidade. A chave é `|S|`, o segundo objetivo usado na busca.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import numpy as np
from pymoo.core.callback import Callback

from alhazen.dominio.trajetoria import Instantaneo, Trajetoria
from alhazen.otimizacao.estrategias.nsga2.problema import colunas_de_bits


class ArquivoPorCardinalidade:
    """Melhor custo já visto por `|S|`, com o conjunto que o produziu."""

    def __init__(self) -> None:
        self._melhores: dict[int, tuple[float, np.ndarray]] = {}

    def registrar(self, colunas: np.ndarray, custo: float) -> bool:
        """Guarda o conjunto se for o melhor da sua cardinalidade. Devolve se guardou."""
        k = int(colunas.size)
        if k == 0 or not np.isfinite(custo):
            return False
        atual = self._melhores.get(k)
        if atual is not None and atual[0] <= custo:
            return False
        self._melhores[k] = (float(custo), np.array(colunas, copy=True))
        return True

    def conjuntos(self) -> list[np.ndarray]:
        """Os conjuntos guardados, em ordem de cardinalidade."""
        return [colunas for _, (_, colunas) in sorted(self._melhores.items())]

    def entradas(self) -> list[tuple[int, float, np.ndarray]]:
        """`(|S|, custo, conjunto)` de cada cardinalidade, em ordem."""
        return [(k, custo, colunas) for k, (custo, colunas) in sorted(self._melhores.items())]

    def custos(self) -> tuple[tuple[int, float], ...]:
        """`(|S|, melhor custo)`, em ordem."""
        return tuple((k, custo) for k, (custo, _) in sorted(self._melhores.items()))

    def __len__(self) -> int:
        return len(self._melhores)


class RegistrarNoArquivo(Callback):  # type: ignore[misc]  # pymoo não publica stubs
    """A cada geração, alimenta o arquivo com a população e a prole e registra a trajetória.

    `apos_absorver`, se dado, roda depois de o arquivo absorver a geração e antes de o
    instantâneo ser tirado, de modo que o que ele alterar no arquivo apareça na mesma geração.
    """

    def __init__(
        self,
        arquivo: ArquivoPorCardinalidade,
        inicio: float | None = None,
        apos_absorver: Callable[[Any], None] | None = None,
        contar_avaliacoes: Callable[[], int] | None = None,
    ) -> None:
        super().__init__()
        self.arquivo = arquivo
        self._inicio = time.perf_counter() if inicio is None else inicio
        self._apos_absorver = apos_absorver
        self._contar_avaliacoes = contar_avaliacoes
        self._instantaneos: list[Instantaneo] = []

    def notify(self, algorithm: Any) -> None:
        for grupo in (algorithm.pop, getattr(algorithm, "off", None)):
            if grupo is None:
                continue
            for individuo in grupo:
                objetivos = getattr(individuo, "F", None)
                if objetivos is None:
                    continue
                self.arquivo.registrar(
                    colunas_de_bits(np.asarray(individuo.X, dtype=bool)), float(objetivos[0])
                )
        if self._apos_absorver is not None:
            self._apos_absorver(algorithm)
        geracao = getattr(algorithm, "n_gen", None)
        self._instantaneos.append(
            Instantaneo(
                iteracao=int(geracao) if geracao else len(self._instantaneos) + 1,
                tempo_seg=time.perf_counter() - self._inicio,
                custos=self.arquivo.custos(),
                avaliacoes=0 if self._contar_avaliacoes is None else self._contar_avaliacoes(),
            )
        )

    def trajetoria(self) -> Trajetoria:
        return Trajetoria(instantaneos=tuple(self._instantaneos))
