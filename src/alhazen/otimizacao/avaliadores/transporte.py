"""Custo ótimo de um conjunto `S` de instalações abertas.

Sem capacidade nas instalações, cada veículo faz locadora → instalação → revenda, e o custo
de levar um veículo de `l` até `r` é

    c[l, r] = min_{c ∈ S} ( d(l, c) + d(c, r) )

O que resta é um problema de transporte locadoras × revendas com esse custo, cujo tamanho
(|L| × |R|) não depende do número de candidatas. O `argmin` diz por qual instalação cada par
passa, e com ele o plano de fluxo é reconstruído sem outra otimização.

O mínimo é calculado em blocos de candidatas. A forma direta usaria um array
(|L|, |S|, |R|), que com todas as candidatas da maior instância passa de 1 GB.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, cast

import numpy as np

from alhazen.dominio.contratos import MatrizDistanciasPort
from alhazen.dominio.entidades import Arco, Instancia
from alhazen.dominio.enums import TipoLoja
from alhazen.dominio.erros import SemSolucaoError
from alhazen.dominio.modelo import instalacoes_com_fluxo, lojas
from alhazen.otimizacao.avaliadores.resolvedores import ResolvedorLpPort, ResolvedorScipy

_LIMITE_BLOCO_BYTES = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class MatrizesTransporte:
    """Distâncias e capacidades da instância, em forma vetorial.

    As colunas de `d_locadoras` e as linhas de `d_revendas` seguem a ordem de `ids_candidatas`.
    """

    d_locadoras: np.ndarray  # (|L|, |C|)
    d_revendas: np.ndarray  # (|C|, |R|)
    ofertas: np.ndarray  # (|L|,)
    demandas: np.ndarray  # (|R|,)
    codigos_locadoras: tuple[str, ...]
    codigos_revendas: tuple[str, ...]
    ids_candidatas: tuple[int, ...]

    @property
    def n_locadoras(self) -> int:
        return len(self.codigos_locadoras)

    @property
    def n_revendas(self) -> int:
        return len(self.codigos_revendas)

    @property
    def n_candidatas(self) -> int:
        return len(self.ids_candidatas)

    def todas_as_colunas(self) -> np.ndarray:
        """Índices de todas as candidatas: o `S` que dá o limite inferior do custo."""
        return np.arange(self.n_candidatas)

    def colunas_de_ids(self, ids: Iterable[int]) -> np.ndarray:
        """Converte ids de localidade em índices de coluna."""
        posicao = {id_: i for i, id_ in enumerate(self.ids_candidatas)}
        faltantes = [id_ for id_ in ids if id_ not in posicao]
        if faltantes:
            raise ValueError(f"Ids que não são candidatas desta instância: {faltantes}")
        return np.array(sorted(posicao[id_] for id_ in ids), dtype=np.int64)


def preparar_matrizes(instancia: Instancia) -> MatrizesTransporte:
    matriz = cast(MatrizDistanciasPort, instancia.matriz_distancias)
    ids_candidatas = tuple(c.id_localidade for c in instancia.candidatas)
    locadoras = [lo for lo in lojas(instancia) if lo.tipo is TipoLoja.LOCADORA]
    revendas = [re for re in lojas(instancia) if re.tipo is TipoLoja.REVENDA]

    d_locadoras = np.array(
        [[matriz.distancia_km(lo.id_localidade, c) for c in ids_candidatas] for lo in locadoras],
        dtype=float,
    ).reshape(len(locadoras), len(ids_candidatas))
    # Lida no sentido revenda → candidata, como no modelo MILP, e transposta para (|C|, |R|).
    d_revendas = np.array(
        [[matriz.distancia_km(re.id_localidade, c) for c in ids_candidatas] for re in revendas],
        dtype=float,
    ).reshape(len(revendas), len(ids_candidatas)).T

    return MatrizesTransporte(
        d_locadoras=d_locadoras,
        d_revendas=d_revendas,
        ofertas=np.array([lo.capacidade for lo in locadoras], dtype=float),
        demandas=np.array([re.capacidade for re in revendas], dtype=float),
        codigos_locadoras=tuple(lo.codigo for lo in locadoras),
        codigos_revendas=tuple(re.codigo for re in revendas),
        ids_candidatas=ids_candidatas,
    )


def _tamanho_bloco(n_locadoras: int, n_revendas: int) -> int:
    """Quantas candidatas cabem num bloco sem passar de `_LIMITE_BLOCO_BYTES`."""
    por_candidata = max(1, n_locadoras * n_revendas * 8)
    return max(1, _LIMITE_BLOCO_BYTES // por_candidata)


def custos_minimos(matrizes: MatrizesTransporte, colunas: np.ndarray) -> np.ndarray:
    """`c[l, r]` para as instalações abertas em `colunas` (índices em `ids_candidatas`)."""
    custo, _ = _minimos(matrizes, colunas, com_rota=False)
    return custo


def custos_minimos_com_rota(
    matrizes: MatrizesTransporte, colunas: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Como `custos_minimos`, mais `rota[l, r]`: a candidata que realiza o mínimo.

    Em caso de empate a escolha é arbitrária: o custo é o mesmo, e o plano é um entre vários
    equivalentes.
    """
    custo, rota = _minimos(matrizes, colunas, com_rota=True)
    assert rota is not None
    return custo, rota


def _minimos(
    matrizes: MatrizesTransporte, colunas: np.ndarray, *, com_rota: bool
) -> tuple[np.ndarray, np.ndarray | None]:
    if colunas.size == 0:
        raise ValueError("Conjunto de instalações vazio: nenhuma rota possível.")

    n_l, n_r = matrizes.n_locadoras, matrizes.n_revendas
    melhor = np.full((n_l, n_r), np.inf)
    rota = np.full((n_l, n_r), -1, dtype=np.int64) if com_rota else None

    passo = _tamanho_bloco(n_l, n_r)
    for inicio in range(0, colunas.size, passo):
        bloco = colunas[inicio : inicio + passo]
        # (|L|, bloco, |R|): d(l, c) + d(c, r) para cada candidata do bloco
        somas = matrizes.d_locadoras[:, bloco][:, :, None] + matrizes.d_revendas[bloco, :][None]
        candidato = somas.min(axis=1)
        if rota is None:
            np.minimum(melhor, candidato, out=melhor)
            continue
        indice_no_bloco = somas.argmin(axis=1)
        melhora = candidato < melhor
        rota = np.where(melhora, bloco[indice_no_bloco], rota)
        melhor = np.where(melhora, candidato, melhor)

    return melhor, rota


@dataclass(frozen=True, slots=True)
class AvaliacaoTransporte:
    """Os dois objetivos de um conjunto e o plano de fluxo correspondente."""

    custo: float
    instalacoes_usadas: tuple[int, ...]
    alocacoes: tuple[Arco, ...]


class AvaliadorTransporte:
    """Resolve, para `S` fixo, o transporte locadoras × revendas:

        min  Σ_l Σ_r  c[l,r] · x[l,r]
        s.a. Σ_r x[l,r] = oferta_l
             Σ_l x[l,r] = demanda_r
             x ≥ 0

    R3 e R5 valem por construção quando o plano é reconstruído a partir da rota.
    """

    def __init__(
        self,
        matrizes: MatrizesTransporte,
        resolvedor: ResolvedorLpPort | None = None,
        *,
        memoizar: bool = True,
        max_entradas: int = 500_000,
    ) -> None:
        oferta, demanda = matrizes.ofertas.sum(), matrizes.demandas.sum()
        if oferta != demanda:
            raise SemSolucaoError(
                f"Rede desbalanceada: oferta {oferta:.0f} ≠ demanda {demanda:.0f}. "
                "O transporte não tem solução viável."
            )
        self._matrizes = matrizes
        self._resolvedor = resolvedor or ResolvedorScipy(matrizes.ofertas, matrizes.demandas)
        self._cache: dict[bytes, float] | None = {} if memoizar else None
        # Ao atingir o teto a memória para de receber entradas, sem descartar as existentes.
        self._max_entradas = max_entradas
        self._acertos = 0
        self._erros = 0

    @staticmethod
    def _chave(colunas: np.ndarray) -> bytes:
        """Chave do conjunto na memória: os índices ordenados, 4 bytes por instalação."""
        return np.sort(colunas).astype(np.int32).tobytes()

    @property
    def avaliacoes_calculadas(self) -> int:
        """Avaliações que resolveram um LP; as atendidas pela memória não contam."""
        return self._erros

    def metricas(self) -> dict[str, Any]:
        """Uso da memória de avaliações, mais as métricas do resolvedor, se houver."""
        consultas = self._acertos + self._erros
        do_backend = getattr(self._resolvedor, "metricas", None)
        return {
            "memoizando": self._cache is not None,
            "acertos": self._acertos,
            "erros": self._erros,
            "taxa_acerto": (self._acertos / consultas) if consultas else 0.0,
            "entradas": len(self._cache) if self._cache is not None else 0,
            "cheio": self._cache is not None and len(self._cache) >= self._max_entradas,
            **(do_backend() if do_backend is not None else {}),
        }

    def limpar_cache(self) -> None:
        if self._cache is not None:
            self._cache.clear()
        self._acertos = self._erros = 0

    def fechar(self) -> None:
        """Libera os recursos do resolvedor (modelo e licença, no Gurobi) e esvazia a memória."""
        fechar_backend = getattr(self._resolvedor, "fechar", None)
        if callable(fechar_backend):
            fechar_backend()
        self.limpar_cache()

    @property
    def matrizes(self) -> MatrizesTransporte:
        return self._matrizes

    def custo(self, colunas: np.ndarray) -> float:
        """Custo ótimo do conjunto, com memória: a busca revisita conjuntos com frequência."""
        if self._cache is None:
            return self._resolver(custos_minimos(self._matrizes, colunas))[0]

        chave = self._chave(colunas)
        guardado = self._cache.get(chave)
        if guardado is not None:
            self._acertos += 1
            return guardado
        self._erros += 1
        valor = self._resolver(custos_minimos(self._matrizes, colunas))[0]
        if len(self._cache) < self._max_entradas:
            self._cache[chave] = valor
        return valor

    def avaliar(self, colunas: np.ndarray) -> AvaliacaoTransporte:
        """Custo e plano de fluxo. Usado só nos pontos finais, e por isso sem memória.

        Cada par (l, r) com fluxo `q` viaja pela instalação da rota, então basta acumular `q`
        nos dois arcos. R2 são as próprias restrições do transporte; R3 vale porque o que
        entra numa instalação é a mesma soma do que sai; R5 vale porque a rota é tomada
        sobre `S`.
        """
        custo_lr, rota = custos_minimos_com_rota(self._matrizes, colunas)
        custo, fluxo = self._resolver(custo_lr)
        alocacoes = self._plano(fluxo, rota)
        return AvaliacaoTransporte(
            custo=custo,
            instalacoes_usadas=instalacoes_com_fluxo(alocacoes),
            alocacoes=alocacoes,
        )

    def _plano(self, fluxo: np.ndarray, rota: np.ndarray) -> tuple[Arco, ...]:
        """Converte `x[l, r]` e a rota em arcos loja → instalação, somando por par."""
        m = self._matrizes
        x = fluxo.reshape(m.n_locadoras, m.n_revendas)
        arcos: dict[tuple[str, int], int] = {}
        for origem, destino in zip(*np.nonzero(x > 0.5), strict=True):
            quantidade = int(round(float(x[origem, destino])))
            if quantidade == 0:
                continue
            id_instalacao = m.ids_candidatas[int(rota[origem, destino])]
            for codigo in (m.codigos_locadoras[origem], m.codigos_revendas[destino]):
                chave = (codigo, id_instalacao)
                arcos[chave] = arcos.get(chave, 0) + quantidade
        return tuple(
            Arco(loja=codigo, instalacao=id_instalacao, fluxo=quantidade)
            for (codigo, id_instalacao), quantidade in sorted(arcos.items())
        )

    def limite_inferior(self) -> float:
        """Custo com todas as candidatas abertas: nenhum ponto da fronteira custa menos.

        O custo não cresce quando `S` aumenta. O limite é frouxo para k pequeno.
        """
        return self.custo(self._matrizes.todas_as_colunas())

    def _resolver(self, custo_lr: np.ndarray) -> tuple[float, np.ndarray]:
        return self._resolvedor.resolver(custo_lr)
