"""Entidades do domínio, imutáveis.

Uma `Candidata` é um local que pode receber instalação; abrir ou não é decisão registrada no
`Resultado`, e não atributo da candidata.
"""

from __future__ import annotations

from dataclasses import dataclass

from alhazen.dominio.enums import StatusSolucao


@dataclass(frozen=True, slots=True)
class Coordenada:
    """Ponto geográfico, em graus decimais."""

    latitude: float
    longitude: float


@dataclass(frozen=True, slots=True)
class Localidade:
    """Município, identificado pelo `id`."""

    id: int
    nome: str
    uf: str
    coordenada: Coordenada


@dataclass(frozen=True, slots=True)
class Locadora:
    """Loja de locação: origem da rede, com oferta de veículos."""

    id_localidade: int
    codigo: str
    oferta: int


@dataclass(frozen=True, slots=True)
class Revenda:
    """Loja de revenda: destino da rede, com demanda de veículos."""

    id_localidade: int
    codigo: str
    demanda: int


@dataclass(frozen=True, slots=True)
class Candidata:
    """Local que pode receber uma instalação de inspeção."""

    id_localidade: int


@dataclass(frozen=True, slots=True)
class Instancia:
    """Um problema concreto: lojas, candidatas e matriz de distâncias."""

    nome: str
    locadoras: tuple[Locadora, ...]
    revendas: tuple[Revenda, ...]
    candidatas: tuple[Candidata, ...]
    # Em uso é sempre um `MatrizDistanciasPort`; o tipo fica aberto para o domínio não
    # depender do contrato na assinatura.
    matriz_distancias: object


@dataclass(frozen=True, slots=True)
class Arco:
    """Fluxo de veículos entre uma loja e uma instalação.

    A loja é identificada pelo código, que não depende da ordem de leitura dos arquivos. O
    sentido (locadora → instalação → revenda) decorre do tipo da loja na instância.
    """

    loja: str
    instalacao: int
    fluxo: int


@dataclass(frozen=True, slots=True)
class Resultado:
    """Um ponto da fronteira, com a solução completa.

    `num_instalacoes` conta as instalações que recebem fluxo. `gap` é `None` quando o método
    não emite certificado de otimalidade.
    """

    custo_logistico: float
    num_instalacoes: int
    instalacoes_abertas: tuple[int, ...]
    tempo_execucao_seg: float
    gap: float | None = None
    status: StatusSolucao = StatusSolucao.OTIMO
    alocacoes: tuple[Arco, ...] = ()
