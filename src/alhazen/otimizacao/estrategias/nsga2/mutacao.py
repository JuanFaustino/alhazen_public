"""Mutação por movimentos sobre o conjunto de instalações abertas.

Neste problema cada bit é uma decisão de abertura, e virá-lo muda `|S|`, que é o segundo
objetivo. Num vetor esparso o bit-flip quase sempre liga um bit, isto é, insere uma
instalação, e raramente produz uma troca, que exige dois bits coordenados. Este operador
sorteia um tipo de movimento e o aplica `passo` vezes, com efeito definido sobre k:

- inserção: abre p candidatas fechadas (k + p);
- retirada: fecha p abertas (k − p);
- troca: p trocas de uma aberta por uma fechada (k).

As candidatas são escolhidas com probabilidade uniforme. A probabilidade de o indivíduo
sofrer mutação é o `prob` da classe-base do pymoo.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from pymoo.core.mutation import Mutation
from pymoo.util import default_random_state

# Ordem dos pesos em `prob_movimentos` e das contagens reportadas.
MOVIMENTOS = ("insercao", "retirada", "troca")


class MutacaoPorMovimentos(Mutation):  # type: ignore[misc]  # pymoo não publica stubs
    """Inserção, retirada e troca, sorteadas por peso."""

    def __init__(
        self,
        prob: float,
        prob_movimentos: tuple[float, float, float],
        passo: int = 1,
    ) -> None:
        super().__init__(prob=prob)
        total = float(sum(prob_movimentos))
        if total <= 0:
            raise ValueError("`prob_movimentos` precisa somar mais que zero.")
        if any(p < 0 for p in prob_movimentos):
            raise ValueError("`prob_movimentos` não admite peso negativo.")
        if passo < 1:
            raise ValueError("`passo` precisa ser ao menos 1.")
        self.prob_movimentos = tuple(p / total for p in prob_movimentos)
        self.passo = passo
        self.aplicados: dict[str, int] = dict.fromkeys(MOVIMENTOS, 0)
        self.aplicados["intactos"] = 0
        # Movimentos impossíveis que foram substituídos por outro.
        self.substituicoes = 0

    @default_random_state  # type: ignore[untyped-decorator]  # decorador do pymoo, sem tipos
    def do(
        self, problem: Any, pop: Any, inplace: bool = True, *args: Any,
        random_state: Any = None, **kwargs: Any,
    ) -> Any:
        """Aplica a mutação e conta os movimentos pela diferença entre antes e depois.

        A classe-base calcula a mutação de toda a população e só então escolhe, por `prob`,
        quem fica com ela; contar dentro de `_do` contaria movimentos que não foram aplicados.
        """
        antes = pop.get("X").astype(bool).copy()
        resultado = super().do(
            problem, pop, inplace, *args, random_state=random_state, **kwargs
        )
        depois = np.asarray(resultado.get("X"), dtype=bool)
        delta = depois.sum(axis=1).astype(int) - antes.sum(axis=1).astype(int)
        mudou = (depois != antes).any(axis=1)
        self.aplicados["intactos"] += int((~mudou).sum())
        self.aplicados["insercao"] += int((mudou & (delta > 0)).sum())
        self.aplicados["retirada"] += int((mudou & (delta < 0)).sum())
        self.aplicados["troca"] += int((mudou & (delta == 0)).sum())
        return resultado

    def _do(
        self, problem: Any, matriz: np.ndarray, *args: Any,
        random_state: Any = None, **kwargs: Any,
    ) -> np.ndarray:
        saida = np.array(matriz, dtype=bool, copy=True)
        tipos = random_state.choice(len(MOVIMENTOS), size=len(saida), p=self.prob_movimentos)
        passos = (
            random_state.integers(1, self.passo + 1, size=len(saida))
            if self.passo > 1
            else np.ones(len(saida), dtype=int)
        )
        for i, (tipo, passo) in enumerate(zip(tipos, passos, strict=True)):
            saida[i], trocou = self._aplicar(saida[i], int(tipo), int(passo), random_state)
            self.substituicoes += int(trocou)
        return saida

    def _aplicar(
        self, x: np.ndarray, tipo: int, passo: int, rng: Any
    ) -> tuple[np.ndarray, bool]:
        """Aplica o movimento, ou outro viável. Devolve `(novo, houve substituição)`.

        Um movimento impossível é substituído, na ordem troca, inserção, retirada, para que
        as probabilidades efetivas não se afastem das declaradas sem registro.
        """
        abertas, fechadas = np.flatnonzero(x), np.flatnonzero(~x)
        for tentativa, indice in enumerate((tipo, 2, 0, 1)):
            novo = self._movimento(x, indice, passo, abertas, fechadas, rng)
            if novo is not None:
                return novo, tentativa > 0
        return x, True

    def _movimento(
        self, x: np.ndarray, tipo: int, passo: int,
        abertas: np.ndarray, fechadas: np.ndarray, rng: Any,
    ) -> np.ndarray | None:
        if tipo == 0:  # inserção
            if fechadas.size == 0:
                return None
            novo = x.copy()
            novo[rng.choice(fechadas, size=min(passo, fechadas.size), replace=False)] = True
            return novo
        if tipo == 1:  # retirada: nunca esvazia o conjunto
            if abertas.size <= 1:
                return None
            novo = x.copy()
            novo[rng.choice(abertas, size=min(passo, abertas.size - 1), replace=False)] = False
            return novo
        if abertas.size == 0 or fechadas.size == 0:  # troca
            return None
        quantas = min(passo, abertas.size, fechadas.size)
        novo = x.copy()
        novo[rng.choice(abertas, size=quantas, replace=False)] = False
        novo[rng.choice(fechadas, size=quantas, replace=False)] = True
        return novo

    def metricas(self) -> dict[str, Any]:
        return {"movimentos_aplicados": dict(self.aplicados), "substituicoes": self.substituicoes}
