"""
Testes da matriz de KPAs do MDM (mdm/matriz.py e dados/kpas.json).
Rode com:  python -m pytest
"""

import pytest

from mdm import repositorio
from mdm.matriz import calcular_matriz, carregar_matriz, nivel_do_elemento, situacao_kpa

from test_paginas import RESPONDENTE, navegador  # noqa: F401  (fixture reaproveitada)


def avaliacoes(nota_padrao, excecoes=None, formato_antigo=False):
    """Monta a lista avaliacoes_por_pratica com a mesma nota em tudo, menos nas exceções."""
    excecoes = excecoes or {}
    lista = []
    for p in repositorio.ler_tabela("praticas"):
        item = {"pratica_nome": p["nome"], "nivel": excecoes.get(p["codigo"], nota_padrao)}
        if not formato_antigo:
            item["pratica_codigo"] = p["codigo"]
        lista.append(item)
    return lista


# ---------------- A matriz em dados/kpas.json ----------------

def test_cada_pratica_esta_em_uma_unica_kpa():
    codigos = [p["codigo"] for p in repositorio.ler_tabela("praticas")]
    usados = [c for k in carregar_matriz()["kpas"] for c in k["praticas"]]
    assert sorted(usados) == sorted(codigos)
    assert len(usados) == len(set(usados)) == 79


def test_cada_elemento_tem_kpa_nos_niveis_esperados():
    matriz = carregar_matriz()
    assert len(matriz["kpas"]) == 35
    for e in matriz["elementos"]:
        niveis = {k["nivel"] for k in matriz["kpas"] if k["elemento"] == e["sigla"]}
        # No modelo CBMDF não há prática para a KPA C5.1 (riscos das práticas de governança)
        esperado = {2, 3, 4} if e["sigla"] == "C" else {2, 3, 4, 5}
        assert niveis == esperado, e["sigla"]


# ---------------- Regras ----------------

@pytest.mark.parametrize("notas, esperado", [
    ([5, 5, 4], "I"),
    ([5, 4, 4], "A"),      # média 4,33: atendida, mas não institucionalizada
    ([5, 5, 3], "A"),      # média 4,33 com uma nota 3
    ([5, 5, 5, 2], "P"),   # média 4,25, mas uma prática em 2
    ([3, 3], "P"),
    ([2, 3], "N"),
    ([0, 0], "NA"),        # tudo "Não se aplica"
    ([], "SR"),            # nada respondido
    ([0, 5, 3], "A"),      # o 0 não entra na média (média 4,0)
])
def test_situacao_kpa(notas, esperado):
    assert situacao_kpa(notas)[0] == esperado


def test_escada():
    assert nivel_do_elemento({2: ["A", "P"], 3: ["A"]}) == 1
    assert nivel_do_elemento({2: ["A", "NA"], 3: ["P"], 4: ["A"]}) == 2
    assert nivel_do_elemento({2: ["A"], 3: ["A"], 4: ["A"], 5: ["A"]}) == 4  # falta institucionalizar
    assert nivel_do_elemento({2: ["I"], 3: ["I"], 4: ["I"], 5: ["A"]}) == 5


# ---------------- Cálculo completo ----------------

def test_tudo_5_chega_ao_nivel_5():
    m = calcular_matriz(avaliacoes(5))
    assert m["nivel"] == 5 and m["nivel_nome"] == "Otimizado"
    assert m["proximo_degrau"] == []


def test_tudo_4_fica_no_nivel_4():
    m = calcular_matriz(avaliacoes(4))
    assert m["nivel"] == 4
    # Para o nível 5: as 30 KPAs dos níveis 2 a 4 precisam ser institucionalizadas
    # (as 5 do nível 5 já estão atendidas com nota 4)
    assert len(m["proximo_degrau"]) == 30
    assert all(k["nivel"] < 5 for k in m["proximo_degrau"])


def test_uma_pratica_fraca_no_nivel_2_segura_o_orgao():
    m = calcular_matriz(avaliacoes(5, {"1.1.1": 2}))  # CIG
    assert m["nivel"] == 1
    assert [k["codigo"] for k in m["proximo_degrau"]] == ["L2.1"]
    lideranca = next(e for e in m["elementos"] if e["sigla"] == "L")
    assert lideranca["nivel"] == 1


def test_resultado_antigo_sem_codigo_da_pratica():
    assert calcular_matriz(avaliacoes(5, formato_antigo=True))["nivel"] == 5



def test_resultado_de_modelo_anterior_nao_tem_matriz():
    """A matriz só vale para o modelo atual (CBMDF): os códigos das práticas mudam entre modelos."""
    assert calcular_matriz(avaliacoes(5), "MODELO-ANTERIOR") is None
    assert calcular_matriz(avaliacoes(5), "CBMDF-2026")["nivel"] == 5

def test_relatorio_e_dashboard_mostram_a_matriz(navegador):  # noqa: F811
    navegador.post("/respondente", data=RESPONDENTE)
    for pratica in repositorio.ler_tabela("praticas"):
        navegador.post("/api/avaliacoes", json={"pratica_id": pratica["id"], "nivel": 4})
    local = navegador.post("/finalizar").headers["Location"]

    relatorio = navegador.get(local).get_data(as_text=True)
    assert "Nível de maturidade MDM" in relatorio
    assert "Matriz de KPAs do MDM" in relatorio
    assert "L2.1" in relatorio and "Próximo degrau" in relatorio

    dashboard = navegador.get("/dashboard").get_data(as_text=True)
    assert "Matriz de KPAs da última avaliação" in dashboard
    assert "4 – Gerenciado" in dashboard
