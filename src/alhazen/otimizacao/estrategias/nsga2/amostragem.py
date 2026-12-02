"""População inicial sorteada por cardinalidade.

O sorteio bit a bit do pymoo liga cada bit com probabilidade 0,5: com milhares de candidatas,
todo indivíduo nasceria com metade delas abertas, longe da faixa de decisão. Aqui sorteia-se
primeiro quantas cidades abrir (k uniforme em 1..k_max) e depois quais.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from pymoo.core.sampling import Sampling


class AmostragemPorCardinalidade(Sampling):  # type: ignore[misc]  # pymoo não publica stubs
    """Sorteia k uniforme em 1..k_max e abre k cidades distintas por indivíduo."""

    def __init__(self, k_max: int) -> None:
        if k_max < 1:
            raise ValueError(f"k_max deve ser ao menos 1; recebido {k_max}.")
        super().__init__()
        self.k_max = k_max

    def _do(
        self,
        problem: Any,
        n_samples: int,
        *args: Any,
        random_state: np.random.Generator | None = None,
        **kwargs: Any,
    ) -> np.ndarray:
        gerador = random_state if random_state is not None else np.random.default_rng()
        teto = min(self.k_max, problem.n_var)

        populacao = np.zeros((n_samples, problem.n_var), dtype=bool)
        for i in range(n_samples):
            k = int(gerador.integers(1, teto + 1))
            populacao[i, gerador.choice(problem.n_var, size=k, replace=False)] = True
        return populacao
