"""Parâmetros das instâncias e dos solvers, como dataclasses imutáveis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from alhazen.dominio.enums import EscopoCandidatas, MetodoDistancia


@dataclass(frozen=True, slots=True)
class ConfigInstancia:
    """Define um cenário de dados: lojas, escopo das candidatas e método de distância."""

    nome: str
    arquivo_locadoras: str
    arquivo_revendas: str
    escopo_candidatas: EscopoCandidatas
    metodo_distancia: MetodoDistancia
    uf: str | None = None  # obrigatório quando o escopo é UF

    def chave(self) -> str:
        """Identificador estável do cenário, usado como nome do artefato em disco."""
        return f"{self.nome}_{self.metodo_distancia.value}"


@dataclass(frozen=True, slots=True)
class ConfigExato:
    """Parâmetros da varredura ε-restrição.

    A faixa de cardinalidades (`k_min`, `k_max`) é parâmetro do método, não do problema.
    """

    k_min: int = 1
    k_max: int | None = None  # None = todas as candidatas da instância
    mip_gap: float | None = 0.0  # 0 = otimalidade provada
    tempo_limite_seg: float | None = None  # por subproblema
    tempo_limite_total_seg: float | None = None  # da varredura inteira
    # Com uma thread por subproblema o tempo medido é esforço de processador, comparável ao
    # do NSGA-II. `None` deixa o padrão do Gurobi, que usa todas.
    threads_por_solve: int | None = None
    semente: int | None = None


@dataclass(frozen=True, slots=True)
class ConfigNsga2:
    """Parâmetros do NSGA-II sobre conjuntos de instalações.

    `k_max` limita a cardinalidade da população inicial, não a busca: mutação e cruzamento
    podem ultrapassá-lo. Sem esse teto a população nasceria com metade das candidatas abertas,
    longe da faixa de decisão.
    """

    k_max: int = 20
    tamanho_populacao: int = 100
    # Critérios de parada: vale o que ocorrer primeiro.
    geracoes: int | None = 200
    tempo_limite_seg: float | None = None
    geracoes_sem_melhora: int | None = None
    # Conta só avaliações calculadas (acerto de memória não conta). Exige `tempo_limite_seg`
    # junto: uma população convergida gera duplicatas e o contador deixa de avançar.
    max_avaliacoes: int | None = None
    # Probabilidade por bit do bit-flip. `None` = 1/n, um bit por indivíduo em média.
    prob_mutacao: float | None = None
    # Probabilidade de o indivíduo passar pela mutação. O bit-flip usa 1,0 (cada bit decide
    # por si); o operador de movimentos sorteia o indivíduo e aplica um movimento.
    prob_mutacao_individuo: float = 1.0
    mutacao: Literal["bitflip", "movimentos"] = "bitflip"
    # Pesos de (inserção, retirada, troca), normalizados para somar 1.
    prob_movimentos: tuple[float, float, float] = (0.33, 0.34, 0.33)
    # O movimento sorteado é repetido p vezes, com p sorteado em 1..passo_mutacao.
    passo_mutacao: int = 1
    prob_cruzamento: float = 0.9
    semente: int | None = None
    memoizar: bool = True
    # LP de transporte: "scipy" roda sem licença; "gurobi" mantém o modelo e reaproveita a base.
    avaliador: Literal["scipy", "gurobi"] = "scipy"


@dataclass(frozen=True, slots=True)
class ConfigOtimizacao:
    """Parâmetros de um subproblema da ε-restrição (Σ Z_i = `num_instalacoes`)."""

    num_instalacoes: int
    mip_gap: float | None = 0.0
    tempo_limite_seg: float | None = None
    semente: int | None = None
