"""O problema biobjetivo na forma que o pymoo consome.

Cromossomo: um bit por candidata, ligado quando a cidade está aberta. O plano de fluxo não
entra no cromossomo, porque o avaliador de transporte o obtém ao ótimo; por isso não há
reparo nem penalidade.

Objetivos, ambos de minimização: `f1` é o custo logístico ótimo do conjunto e `f2` é `|S|`.
`|S|` é uma cota superior do número de instalações que recebem fluxo; o valor exato é
recalculado nos pontos finais (ver `solver.py`).

A única restrição é `|S| ≥ 1`. Precisa ser restrição, e não custo alto: com `f2 = 0` o
conjunto vazio seria não dominado e ficaria na fronteira.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from pymoo.core.problem import ElementwiseProblem

from alhazen.otimizacao.avaliadores.transporte import AvaliadorTransporte

# Finito de propósito: infinito viraria `nan` no cálculo da distância de aglomeração.
_CUSTO_INVIAVEL = 1e30


def colunas_de_bits(bits: np.ndarray) -> np.ndarray:
    """Cromossomo → índices das candidatas abertas."""
    return np.flatnonzero(bits)


def bits_de_colunas(colunas: np.ndarray, n_candidatas: int) -> np.ndarray:
    """Índices das candidatas abertas → cromossomo."""
    bits = np.zeros(n_candidatas, dtype=bool)
    bits[colunas] = True
    return bits


class ProblemaLocalizacao(ElementwiseProblem):  # type: ignore[misc]  # pymoo não publica stubs
    """Localização de instalações como problema biobjetivo binário."""

    def __init__(self, avaliador: AvaliadorTransporte, **kwargs: Any) -> None:
        self.avaliador = avaliador
        super().__init__(
            n_var=avaliador.matrizes.n_candidatas,
            n_obj=2,
            n_ieq_constr=1,
            xl=0,
            xu=1,
            vtype=bool,
            **kwargs,
        )

    def _evaluate(self, x: np.ndarray, out: dict[str, Any], *args: Any, **kwargs: Any) -> None:
        colunas = colunas_de_bits(x)
        # g ≤ 0 é viável: com |S| ≥ 1 dá no máximo 0; com S vazio dá 1.
        out["G"] = np.array([1.0 - float(colunas.size)])
        if colunas.size == 0:
            out["F"] = np.array([_CUSTO_INVIAVEL, 0.0])
            return
        out["F"] = np.array([self.avaliador.custo(colunas), float(colunas.size)])
