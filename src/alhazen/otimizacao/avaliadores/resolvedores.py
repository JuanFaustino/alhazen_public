"""Resolvedores do LP de transporte.

As restrições dependem só do formato da instância; de uma avaliação para outra mudam apenas
os custos. O `ResolvedorScipy` remonta o problema a cada chamada e roda sem licença. O
`ResolvedorGurobi` monta o modelo uma vez e reaproveita a base da resolução anterior.

Ambos usam simplex dual, que termina num vértice: como a matriz do transporte é totalmente
unimodular e as capacidades são inteiras, o fluxo sai inteiro sem variável inteira.
"""

from __future__ import annotations

import time
from typing import Any, Protocol, cast

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog

from alhazen.dominio.erros import SemSolucaoError

_METODO_SCIPY = "highs-ds"  # simplex dual
_METODO_GUROBI = 1  # simplex dual

# A licença WLS do Gurobi renova o token pela rede durante a execução, e uma queda curta de
# conexão derrubaria uma busca de horas. As esperas entre tentativas somam cerca de 29 min;
# depois disso o erro sobe.
_ESPERAS_DE_LICENCA_SEG = (5.0, 15.0, 30.0, 60.0, 120.0, 300.0, 300.0, 300.0, 300.0, 300.0)

# Falha de rede e falha de credencial chegam com o mesmo código de erro; só o texto as separa.
_SINAIS_DE_REDE = (
    "could not resolve host",
    "failed to connect",
    "connection",
    "network",
    "timed out",
    "timeout",
    "token",
    "temporarily unavailable",
)


class ResolvedorLpPort(Protocol):
    """Resolve o transporte para uma matriz de custos."""

    def resolver(self, custo_lr: np.ndarray) -> tuple[float, np.ndarray]:
        """Devolve `(custo ótimo, fluxo x[l, r] achatado)`."""
        ...


def _restricoes(n_locadoras: int, n_revendas: int) -> sp.csr_matrix:
    """`A_eq` do transporte, com `x` achatado na ordem (locadora, revenda).

    As primeiras `|L|` linhas somam o que cada locadora envia; as `|R|` seguintes, o que cada
    revenda recebe.
    """
    envia = sp.kron(sp.eye(n_locadoras), np.ones((1, n_revendas)))
    recebe = sp.kron(np.ones((1, n_locadoras)), sp.eye(n_revendas))
    return cast(sp.csr_matrix, sp.vstack([envia, recebe]).tocsr())


class ResolvedorScipy:
    """Resolve com `scipy.optimize.linprog` (HiGHS)."""

    def __init__(self, ofertas: np.ndarray, demandas: np.ndarray) -> None:
        self._a_eq = _restricoes(len(ofertas), len(demandas))
        self._b_eq = np.concatenate([ofertas, demandas])

    def resolver(self, custo_lr: np.ndarray) -> tuple[float, np.ndarray]:
        resultado = linprog(
            custo_lr.ravel(),
            A_eq=self._a_eq,
            b_eq=self._b_eq,
            bounds=(0, None),
            method=_METODO_SCIPY,
        )
        if not resultado.success:
            raise SemSolucaoError(f"Transporte sem solução: {resultado.message}")
        return float(resultado.fun), np.asarray(resultado.x)


class ResolvedorGurobi:
    """Modelo Gurobi persistente: montado uma vez, só os custos mudam entre avaliações.

    Exige licença. Em execução paralela, um resolvedor por processo.
    """

    def __init__(self, ofertas: np.ndarray, demandas: np.ndarray) -> None:
        import gurobipy as gp

        self._gp = gp
        self._esperas = 0
        self._tempo_esperando_seg = 0.0
        self._modelo = gp.Model("transporte")
        self._modelo.Params.OutputFlag = 0
        self._modelo.Params.Method = _METODO_GUROBI
        self._x = self._modelo.addMVar((len(ofertas), len(demandas)), lb=0.0)
        self._modelo.addConstr(self._x.sum(axis=1) == ofertas)
        self._modelo.addConstr(self._x.sum(axis=0) == demandas)
        self._modelo.update()

    def resolver(self, custo_lr: np.ndarray) -> tuple[float, np.ndarray]:
        self._modelo.setObjective((self._x * custo_lr).sum(), self._gp.GRB.MINIMIZE)
        self._otimizar_insistindo()
        if self._modelo.Status != self._gp.GRB.OPTIMAL:
            raise SemSolucaoError(
                f"Transporte sem solução ótima (status Gurobi {self._modelo.Status})."
            )
        return float(self._modelo.ObjVal), np.asarray(self._x.X).ravel()

    def _otimizar_insistindo(self) -> None:
        """Repete `optimize()` quando a falha é de rede; qualquer outra sobe na hora.

        O tempo de espera conta no orçamento da execução e é publicado em `metricas()`.
        """
        for espera in (*_ESPERAS_DE_LICENCA_SEG, None):
            try:
                self._modelo.optimize()
            except self._gp.GurobiError as erro:
                if espera is None or not _e_falha_de_rede(erro):
                    raise
                self._esperas += 1
                self._tempo_esperando_seg += espera
                time.sleep(espera)
            else:
                return

    def metricas(self) -> dict[str, Any]:
        return {
            "esperas_de_licenca": self._esperas,
            "tempo_esperando_licenca_seg": self._tempo_esperando_seg,
        }

    def fechar(self) -> None:
        """Libera o modelo e o ambiente."""
        modelo = cast(Any, getattr(self, "_modelo", None))
        if modelo is not None:
            modelo.dispose()
            self._modelo = None  # type: ignore[assignment]


def _e_falha_de_rede(erro: Exception) -> bool:
    return any(sinal in str(erro).lower() for sinal in _SINAIS_DE_REDE)
