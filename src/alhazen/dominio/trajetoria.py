"""Trajetória de convergência: o melhor custo por cardinalidade ao longo da busca.

A cardinalidade registrada é `|S|`, o tamanho do conjunto aberto, que é uma cota superior do
número de instalações que recebem fluxo. A fronteira final é rotulada pelo fluxo, então o que
se lê da trajetória deve ser confirmado nela.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Instantaneo:
    """O melhor custo por cardinalidade ao fim de uma iteração."""

    iteracao: int
    tempo_seg: float
    custos: tuple[tuple[int, float], ...]  # (|S|, melhor custo), ordenado por |S|
    avaliacoes: int = 0  # avaliações calculadas até aqui; zero se o método não as conta

    def por_cardinalidade(self) -> dict[int, float]:
        return dict(self.custos)


@dataclass(frozen=True, slots=True)
class Trajetoria:
    """A sequência de instantâneos de uma execução."""

    instantaneos: tuple[Instantaneo, ...] = field(default_factory=tuple)

    def __len__(self) -> int:
        return len(self.instantaneos)

    def __bool__(self) -> bool:
        return bool(self.instantaneos)

    @property
    def duracao_seg(self) -> float:
        return self.instantaneos[-1].tempo_seg if self.instantaneos else 0.0

    def marcos(self) -> tuple[Instantaneo, ...]:
        """Só as iterações em que algo melhorou.

        Melhora é um `|S|` ficar mais barato ou aparecer um `|S|` inédito. O primeiro
        instantâneo entra sempre.
        """
        marcos: list[Instantaneo] = []
        melhor: dict[int, float] = {}
        for foto in self.instantaneos:
            atual = foto.por_cardinalidade()
            if any(k not in melhor or c < melhor[k] for k, c in atual.items()):
                marcos.append(foto)
                for k, c in atual.items():
                    melhor[k] = min(c, melhor.get(k, c))
        return tuple(marcos)


def custos_em_delta(marcos: Sequence[Instantaneo]) -> list[tuple[tuple[int, float], ...]]:
    """Por marco, só as cardinalidades cujo custo mudou desde o marco anterior.

    Reduz o tamanho da curva gravada. Como o arquivo por cardinalidade só melhora, quem lê
    reconstrói a curva acumulando os marcos, e a mesma leitura serve para a curva completa.
    """
    anterior: dict[int, float] = {}
    saida: list[tuple[tuple[int, float], ...]] = []
    for foto in marcos:
        mudou = tuple((k, c) for k, c in foto.custos if anterior.get(k) != c)
        saida.append(mudou)
        anterior.update(dict(foto.custos))
    return saida
