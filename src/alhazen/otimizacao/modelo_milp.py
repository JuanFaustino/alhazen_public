"""Formulação MILP do subproblema da ε-restrição, em Pyomo.

- variáveis: `Z[ic]` binária (instalação aberta) e `f[l, ic]` inteira ≥ 0 (fluxo de veículos);
- objetivo: min Σ f · distância;
- R2: cada loja escoa toda a sua capacidade;
- R3: conservação de fluxo em cada instalação;
- R4: Σ Z = k;
- R5.1: instalação aberta recebe algum fluxo (Σf ≥ Z);
- R5.2: instalação fechada não recebe fluxo (Σf ≤ M·Z).

A cardinalidade é exata (= k), e não ≤ k: a varredura decompõe o problema em classes de
cardinalidade disjuntas, e a união das soluções, depois do filtro de dominância, é a mesma
fronteira da forma ≤ k. Com ≤ k cada subproblema reconsidera as cardinalidades anteriores, com
relaxação mais fraca, e os incumbentes pioram nas instâncias em que o solver não fecha.
"""

from __future__ import annotations

from typing import cast

import pyomo.environ as pyo

from alhazen.dominio.contratos import MatrizDistanciasPort
from alhazen.dominio.entidades import Instancia

# Sinal de cada loja na conservação de fluxo: a locadora fornece, a revenda recebe.
_SENTIDO_LOCADORA = -1
_SENTIDO_REVENDA = 1


def construir_modelo(instancia: Instancia, num_instalacoes: int) -> pyo.ConcreteModel:
    """Monta o modelo Pyomo da instância para `num_instalacoes` (k) instalações abertas."""
    locadoras = instancia.locadoras
    revendas = instancia.revendas
    n_locadoras = len(locadoras)
    ids_loja = [lo.id_localidade for lo in locadoras] + [re.id_localidade for re in revendas]
    indices_lojas = list(range(len(ids_loja)))
    ids_candidatas = [c.id_localidade for c in instancia.candidatas]
    matriz = cast(MatrizDistanciasPort, instancia.matriz_distancias)

    capacidade: dict[int, int] = {i: locadoras[i].oferta for i in range(n_locadoras)}
    capacidade.update({n_locadoras + j: revendas[j].demanda for j in range(len(revendas))})
    sentido = {i: _SENTIDO_LOCADORA for i in range(n_locadoras)}
    sentido.update({n_locadoras + j: _SENTIDO_REVENDA for j in range(len(revendas))})
    distancia = {
        (i, ic): matriz.distancia_km(ids_loja[i], ic)
        for i in indices_lojas
        for ic in ids_candidatas
    }
    big_m = sum(capacidade.values())  # cota superior do fluxo por instalação

    m = pyo.ConcreteModel()
    m.L = pyo.Set(initialize=indices_lojas)
    m.IC = pyo.Set(initialize=ids_candidatas)
    m.k = pyo.Param(initialize=num_instalacoes, mutable=True, within=pyo.NonNegativeIntegers)

    m.Z = pyo.Var(m.IC, domain=pyo.Binary)
    m.f = pyo.Var(m.L, m.IC, domain=pyo.NonNegativeIntegers)

    m.custo_logistico = pyo.Objective(
        expr=sum(m.f[i, ic] * distancia[i, ic] for i in m.L for ic in m.IC),
        sense=pyo.minimize,
    )

    m.r2_capacidade_loja = pyo.Constraint(
        m.L, rule=lambda m, i: sum(m.f[i, ic] for ic in m.IC) == capacidade[i]
    )
    m.r3_conservacao = pyo.Constraint(
        m.IC, rule=lambda m, ic: sum(sentido[i] * m.f[i, ic] for i in m.L) == 0
    )
    m.r4_num_instalacoes = pyo.Constraint(rule=lambda m: sum(m.Z[ic] for ic in m.IC) == m.k)
    m.r51_abre_se_ha_fluxo = pyo.Constraint(
        m.IC, rule=lambda m, ic: sum(m.f[i, ic] for i in m.L) >= m.Z[ic]
    )
    m.r52_fechada_sem_fluxo = pyo.Constraint(
        m.IC, rule=lambda m, ic: sum(m.f[i, ic] for i in m.L) <= big_m * m.Z[ic]
    )
    return m
