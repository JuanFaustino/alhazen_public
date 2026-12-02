"""Enumerações do domínio."""

from enum import Enum


class MetodoDistancia(Enum):
    """Método de cálculo da distância entre duas localidades."""

    HAVERSINE = "haversine"
    OSRM = "osrm"


class TipoLoja(Enum):
    """Papel de uma loja na rede: origem (oferta) ou destino (demanda)."""

    LOCADORA = "locadora"
    REVENDA = "revenda"


class StatusSolucao(Enum):
    """Garantia que acompanha uma solução.

    `OTIMO`: otimalidade provada pelo método exato. `INCUMBENTE`: melhor solução do método
    exato ao atingir o tempo-limite, com gap conhecido. `HEURISTICO`: sem certificado.
    """

    OTIMO = "otimo"
    INCUMBENTE = "incumbente"
    HEURISTICO = "heuristico"


class EscopoCandidatas(Enum):
    """Quais cidades são candidatas a receber instalação."""

    MESMAS_LOJAS = "mesmas_lojas"  # as cidades que têm loja
    REGIAO = "regiao"  # cidades dentro do retângulo que envolve as lojas
    UF = "uf"  # todas as cidades de uma UF
    BR = "br"  # todas as localidades
