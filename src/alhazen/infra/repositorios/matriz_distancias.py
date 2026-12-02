"""Matriz de distâncias em memória.

A primeira linha e a primeira coluna do array guardam os ids das localidades; `m[i][j]` é a
distância, em km, do id da linha i ao id da coluna j.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

Matriz = NDArray[np.float64]


class MatrizDistancias:
    """Distância entre duas localidades pelos ids (`MatrizDistanciasPort`)."""

    def __init__(self, matriz: Matriz) -> None:
        self._matriz = matriz
        self._linha_por_id = {int(v): i + 1 for i, v in enumerate(matriz[1:, 0])}
        self._coluna_por_id = {int(v): j + 1 for j, v in enumerate(matriz[0, 1:])}

    def distancia_km(self, origem_id: int, destino_id: int) -> float:
        try:
            i = self._linha_por_id[origem_id]
            j = self._coluna_por_id[destino_id]
        except KeyError as erro:
            raise KeyError(f"Id ausente na matriz de distâncias: {erro}") from erro
        return float(self._matriz[i, j])

    def submatriz(self, ids_linhas: list[int], ids_colunas: list[int]) -> MatrizDistancias:
        """Nova matriz só com as linhas e colunas pedidas."""
        try:
            li = [self._linha_por_id[i] for i in ids_linhas]
            co = [self._coluna_por_id[j] for j in ids_colunas]
        except KeyError as erro:
            raise KeyError(f"Id ausente ao fatiar a matriz: {erro}") from erro
        nova = np.zeros((len(li) + 1, len(co) + 1), dtype=np.float64)
        nova[0, 1:] = ids_colunas
        nova[1:, 0] = ids_linhas
        nova[1:, 1:] = self._matriz[np.ix_(li, co)]
        return MatrizDistancias(nova)

    def como_array(self) -> Matriz:
        """O array completo, com as linhas e colunas de ids."""
        return self._matriz
