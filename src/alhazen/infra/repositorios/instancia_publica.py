"""Leitura das instâncias no formato do repositório público.

Cada instância é uma pasta com `instance.json` (lojas e candidatas) e `distances.csv.gz`
(distâncias dos municípios com loja, nas linhas, até os municípios candidatos, nas colunas).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import numpy as np

from alhazen.dominio.entidades import Candidata, Instancia, Locadora, Revenda
from alhazen.infra.repositorios.matriz_distancias import MatrizDistancias

NOME_JSON = "instance.json"
NOME_DISTANCIAS = "distances.csv.gz"


def carregar_instancia(pasta: Path | str) -> Instancia:
    pasta = Path(pasta)
    dados: dict[str, Any] = json.loads((pasta / NOME_JSON).read_text(encoding="utf-8"))
    return Instancia(
        nome=dados["name"],
        locadoras=tuple(
            Locadora(loja["municipality"], loja["id"], loja["supply"])
            for loja in dados["rental_stores"]
        ),
        revendas=tuple(
            Revenda(loja["municipality"], loja["id"], loja["demand"])
            for loja in dados["resale_stores"]
        ),
        candidatas=tuple(Candidata(municipio) for municipio in dados["candidates"]),
        matriz_distancias=_carregar_distancias(pasta / NOME_DISTANCIAS),
    )


def _carregar_distancias(caminho: Path) -> MatrizDistancias:
    with gzip.open(caminho, "rt", encoding="utf-8") as arquivo:
        cabecalho = arquivo.readline().strip().split(",")
        corpo = np.atleast_2d(np.loadtxt(arquivo, delimiter=",", dtype=np.float64))
    # O canto superior esquerdo traz um rótulo; no array ele vira zero.
    matriz = np.zeros((corpo.shape[0] + 1, corpo.shape[1]), dtype=np.float64)
    matriz[0, 1:] = [float(municipio) for municipio in cabecalho[1:]]
    matriz[1:, :] = corpo
    return MatrizDistancias(matriz)
