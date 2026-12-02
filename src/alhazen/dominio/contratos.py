"""Contratos entre as camadas, como `typing.Protocol`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from alhazen.dominio.configuracao import ConfigInstancia, ConfigOtimizacao
from alhazen.dominio.entidades import (
    Coordenada,
    Instancia,
    Locadora,
    Localidade,
    Resultado,
    Revenda,
)


class MatrizDistanciasPort(Protocol):
    """Consulta distâncias entre localidades e restringe a um subconjunto de ids."""

    def distancia_km(self, origem_id: int, destino_id: int) -> float: ...

    def submatriz(self, ids_linhas: list[int], ids_colunas: list[int]) -> MatrizDistanciasPort:
        ...


class CalculadorDistanciaPort(Protocol):
    """Calcula a distância, em km, entre dois pontos."""

    def calcular_km(self, a: Coordenada, b: Coordenada) -> float: ...


class LocalidadeRepositorioPort(Protocol):
    """Fonte das localidades."""

    def listar(self) -> list[Localidade]: ...


class LojaRepositorioPort(Protocol):
    """Fonte das lojas; locadoras e revendas ficam em arquivos separados."""

    def listar_locadoras(self, nome_arquivo: str) -> list[Locadora]: ...

    def listar_revendas(self, nome_arquivo: str) -> list[Revenda]: ...


class InstanciaRepositorioPort(Protocol):
    """Persistência de instâncias, com a configuração que as gerou."""

    def existe(self, chave: str) -> bool: ...

    def salvar(self, config: ConfigInstancia, instancia: Instancia) -> None: ...

    def carregar(self, chave: str) -> Instancia: ...


class OtimizadorPort(Protocol):
    """Resolve um subproblema da ε-restrição, para um k dado. Interno ao método exato."""

    def otimizar(self, instancia: Instancia, config: ConfigOtimizacao) -> Resultado: ...


class FronteiraPort(Protocol):
    """Um método de solução: recebe a instância e devolve a fronteira de Pareto.

    A configuração vai no construtor, porque cada método tem parâmetros próprios. A saída são
    pontos não dominados, ordenados por `num_instalacoes`.
    """

    def resolver(
        self,
        instancia: Instancia,
        *,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[Resultado]: ...

    def tag(self) -> str:
        """Sufixo curto que nomeia os artefatos deste método."""
        ...

    def descrever(self) -> dict[str, Any]:
        """Nome, formulação, backend e configuração, para os metadados do experimento."""
        ...


class ResultadoRepositorioPort(Protocol):
    """Escrita dos resultados."""

    def salvar(self, resultado: Resultado) -> None: ...
