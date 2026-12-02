"""Definição do problema, independente do método de solução.

Calcula os dois objetivos e verifica a viabilidade de qualquer solução, venha do método
exato ou do evolutivo.

Restrições (nomes da dissertação):

- R2: cada loja escoa exatamente a sua capacidade (oferta da locadora, demanda da revenda);
- R3: conservação de fluxo em cada instalação;
- R5: só passa fluxo por instalação aberta.

A restrição de cardinalidade não está aqui: ela pertence à ε-restrição, que é do método exato.

Objetivos, ambos de minimização:

- f1: custo logístico, Σ fluxo × distância (veículo·km);
- f2: número de instalações que recebem fluxo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from alhazen.dominio.contratos import MatrizDistanciasPort
from alhazen.dominio.entidades import Arco, Instancia, Resultado
from alhazen.dominio.enums import TipoLoja
from alhazen.dominio.erros import SolucaoInvalidaError

# Tolerância relativa na conferência do custo: a soma de milhares de parcelas em ponto
# flutuante acumula arredondamento. Os fluxos são inteiros e não precisam de tolerância.
_TOLERANCIA_CUSTO = 1e-6


@dataclass(frozen=True, slots=True)
class Loja:
    """Locadora ou revenda, numa forma única para o modelo e os relatórios."""

    codigo: str
    id_localidade: int
    capacidade: int  # oferta, se locadora; demanda, se revenda
    tipo: TipoLoja
    posicao: int  # locadoras primeiro, depois revendas

    @property
    def eh_locadora(self) -> bool:
        return self.tipo is TipoLoja.LOCADORA


def lojas(instancia: Instancia) -> list[Loja]:
    """Todas as lojas da instância: locadoras primeiro, depois revendas."""
    resultado = [
        Loja(lo.codigo, lo.id_localidade, lo.oferta, TipoLoja.LOCADORA, i)
        for i, lo in enumerate(instancia.locadoras)
    ]
    deslocamento = len(instancia.locadoras)
    resultado += [
        Loja(re.codigo, re.id_localidade, re.demanda, TipoLoja.REVENDA, deslocamento + j)
        for j, re in enumerate(instancia.revendas)
    ]
    return resultado


def lojas_por_codigo(instancia: Instancia) -> dict[str, Loja]:
    return {loja.codigo: loja for loja in lojas(instancia)}


def custo_logistico(instancia: Instancia, alocacoes: tuple[Arco, ...]) -> float:
    """Primeiro objetivo: Σ fluxo × distância, recalculado a partir do plano de fluxo."""
    matriz = cast(MatrizDistanciasPort, instancia.matriz_distancias)
    indice = lojas_por_codigo(instancia)
    total = 0.0
    for arco in alocacoes:
        loja = indice.get(arco.loja)
        if loja is None:
            raise SolucaoInvalidaError(
                f"Arco cita a loja {arco.loja!r}, que não existe em {instancia.nome!r}."
            )
        total += arco.fluxo * matriz.distancia_km(loja.id_localidade, arco.instalacao)
    return total


def instalacoes_com_fluxo(alocacoes: tuple[Arco, ...]) -> tuple[int, ...]:
    """Instalações que recebem fluxo, ordenadas por id. Sua contagem é o segundo objetivo."""
    return tuple(sorted({arco.instalacao for arco in alocacoes if arco.fluxo > 0}))


def verificar_instancia(instancia: Instancia) -> None:
    """Exige oferta total igual à demanda total; sem isso R2 e R3 são incompatíveis."""
    oferta = sum(lo.oferta for lo in instancia.locadoras)
    demanda = sum(re.demanda for re in instancia.revendas)
    if oferta != demanda:
        raise SolucaoInvalidaError(
            f"Instância {instancia.nome!r} desbalanceada: oferta total {oferta} "
            f"≠ demanda total {demanda}. O modelo exige rede balanceada."
        )


def violacoes(instancia: Instancia, resultado: Resultado) -> list[str]:
    """Lista todas as violações de R2, R3, R5 e de coerência; vazia se a solução é válida."""
    indice = lojas_por_codigo(instancia)
    achados: list[str] = []

    escoado: dict[str, int] = {}
    entrada: dict[int, int] = {}
    saida: dict[int, int] = {}
    lojas_desconhecidas = False
    for arco in resultado.alocacoes:
        loja = indice.get(arco.loja)
        if loja is None:
            achados.append(f"arco {arco.loja}->{arco.instalacao}: loja não existe na instância.")
            lojas_desconhecidas = True
            continue
        if arco.fluxo < 0:
            achados.append(f"arco {arco.loja}->{arco.instalacao}: fluxo negativo ({arco.fluxo}).")
        escoado[arco.loja] = escoado.get(arco.loja, 0) + arco.fluxo
        destino = entrada if loja.eh_locadora else saida
        destino[arco.instalacao] = destino.get(arco.instalacao, 0) + arco.fluxo

    for loja in indice.values():
        movido = escoado.get(loja.codigo, 0)
        if movido != loja.capacidade:
            achados.append(
                f"R2 violada na loja {loja.codigo} ({loja.tipo.value}): "
                f"escoou {movido}, capacidade {loja.capacidade}."
            )

    for id_instalacao in sorted(set(entrada) | set(saida)):
        recebido, enviado = entrada.get(id_instalacao, 0), saida.get(id_instalacao, 0)
        if recebido != enviado:
            achados.append(
                f"R3 violada na instalação {id_instalacao}: entrou {recebido}, saiu {enviado}."
            )

    usadas = set(instalacoes_com_fluxo(resultado.alocacoes))
    for id_instalacao in sorted(usadas - set(resultado.instalacoes_abertas)):
        achados.append(f"R5 violada: instalação {id_instalacao} recebe fluxo mas não está aberta.")

    return achados + _incoerencias(instancia, resultado, usadas, lojas_desconhecidas)


def _incoerencias(
    instancia: Instancia,
    resultado: Resultado,
    usadas: set[int],
    lojas_desconhecidas: bool,
) -> list[str]:
    """Confere os campos do `Resultado` contra o plano de fluxo que ele carrega."""
    achados: list[str] = []

    ids_candidatas = {c.id_localidade for c in instancia.candidatas}
    for id_instalacao in sorted(set(resultado.instalacoes_abertas) - ids_candidatas):
        achados.append(f"instalação {id_instalacao} não é candidata desta instância.")

    if resultado.num_instalacoes != len(usadas):
        achados.append(
            f"num_instalacoes={resultado.num_instalacoes} não bate com as "
            f"{len(usadas)} instalações que operam (o 2º objetivo vem do fluxo)."
        )

    if lojas_desconhecidas:
        # Sem as lojas que faltam não há como recalcular o custo.
        return achados

    esperado = custo_logistico(instancia, resultado.alocacoes)
    if abs(esperado - resultado.custo_logistico) / max(abs(esperado), 1.0) > _TOLERANCIA_CUSTO:
        achados.append(
            f"custo_logistico={resultado.custo_logistico} não bate com o fluxo "
            f"(recalculado: {esperado})."
        )
    return achados


def verificar_solucao(instancia: Instancia, resultado: Resultado) -> None:
    """Levanta `SolucaoInvalidaError` se o `resultado` violar o modelo."""
    achados = violacoes(instancia, resultado)
    if achados:
        lista = "\n  - ".join(achados)
        raise SolucaoInvalidaError(
            f"Solução inválida para {instancia.nome!r} "
            f"(k={resultado.num_instalacoes}), {len(achados)} violação(ões):\n  - {lista}"
        )


def filtrar_nao_dominados(resultados: list[Resultado]) -> list[Resultado]:
    """Mantém um ponto só se for estritamente mais barato que todo ponto com menos instalações."""
    fronteira: list[Resultado] = []
    melhor_custo = float("inf")
    for resultado in sorted(resultados, key=lambda r: (r.num_instalacoes, r.custo_logistico)):
        if resultado.custo_logistico < melhor_custo:
            fronteira.append(resultado)
            melhor_custo = resultado.custo_logistico
    return fronteira
