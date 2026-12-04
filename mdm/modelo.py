"""
Versão do modelo MDM (a lista de dimensões, critérios e práticas).

O modelo em uso vem da planilha do CBMDF e fica em dados/; o nome da versão
fica em dados/modelo.json. Cada resultado finalizado guarda a versão em que
foi feito. A matriz de KPAs só vale para resultados da versão atual, porque
os códigos das práticas mudam de um modelo para outro.
"""

import json

from . import repositorio

# Versão dos resultados gravados antes de existir o controle de versões
VERSAO_INICIAL = "MODELO-ANTERIOR"


def versao_atual():
    """Nome da versão do modelo em uso, ex.: "CBMDF-2026"."""
    caminho = repositorio.PASTA_DADOS_PADRAO / "modelo.json"
    return json.loads(caminho.read_text(encoding="utf-8"))["versao"]


def versao_do_resultado(resultado):
    """Versão do modelo em que um resultado foi feito."""
    return resultado.get("modelo_versao") or VERSAO_INICIAL


def e_versao_atual(versao):
    return versao is None or versao == versao_atual()
