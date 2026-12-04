"""
Testes das telas: simula uma pessoa usando o sistema no navegador.
Rode com:  python -m pytest
"""

import pytest

from mdm import repositorio


@pytest.fixture
def navegador(tmp_path, monkeypatch):
    """Um "navegador" de teste, gravando os dados numa pasta temporária."""
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste")
    monkeypatch.setattr(repositorio, "PASTA_DADOS", tmp_path)
    from api import app
    app.config["TESTING"] = True
    return app.test_client()


RESPONDENTE = {
    "name": "Ana Souza",
    "email": "ana@economia.df.gov.br",
    "cargo": "Analista",
    "orgao": "SECRETARIA DE ESTADO DE ECONOMIA DO DISTRITO FEDERAL",
    "processo_sei": "00480-00001743/2026-71",
}


def test_paginas_abrem(navegador):
    for caminho in ("/", "/respondente", "/resultados", "/dashboard"):
        resposta = navegador.get(caminho)
        assert resposta.status_code == 200, caminho
    assert "Avalie a Maturidade" in navegador.get("/").get_data(as_text=True)


def test_questionario_sem_respondente_volta_para_o_formulario(navegador):
    resposta = navegador.get("/questionario")
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/respondente")


def test_formulario_mostra_erros(navegador):
    html = navegador.post("/respondente", data={**RESPONDENTE, "email": "ana@", "processo_sei": "123"}).get_data(as_text=True)
    assert "Email inválido" in html
    assert "Use o formato" in html


def test_avaliacao_completa(navegador):
    # 1. Dados do respondente
    resposta = navegador.post("/respondente", data=RESPONDENTE)
    assert resposta.headers["Location"].endswith("/questionario")

    # 2. Questionário: mostra as práticas da primeira dimensão
    html = navegador.get("/questionario").get_data(as_text=True)
    assert "1.1.1 Funcionamento" in html
    assert "2. AMBIENTAL" in html  # aba da dimensão
    assert "let respondidas = 0;" in html  # o JavaScript recebe o número certo

    # Finalizar sem nenhuma resposta não deixa
    resposta = navegador.post("/finalizar")
    assert resposta.headers["Location"].endswith("/questionario")

    # 3. Responde todas as práticas com nota 4 (como o JavaScript faz)
    for pratica in repositorio.ler_tabela("praticas"):
        evidencia = "Ata do CIG" if pratica["id"] == 1 else ""
        r = navegador.post("/api/avaliacoes", json={"pratica_id": pratica["id"], "nivel": 4, "evidencia": evidencia})
        assert r.status_code == 200

    # Avaliação pendente aparece na página inicial
    assert "Avaliação em andamento" in navegador.get("/").get_data(as_text=True)
    assert "4,00" in navegador.get("/resultados").get_data(as_text=True)

    # 4. Finaliza e vai para o relatório
    resposta = navegador.post("/finalizar")
    assert "/relatorio/" in resposta.headers["Location"]
    relatorio = navegador.get(resposta.headers["Location"]).get_data(as_text=True)
    assert "Otimizado" in relatorio
    assert "Ana Souza" in relatorio
    assert "Ata do CIG" in relatorio
    assert "<svg" in relatorio  # gráficos
    assert "Nota final = média ponderada das dimensões" in relatorio
    assert "(2 × 4,00 + 1 × 4,00 + 1 × 4,00)" in relatorio

    # 5. Depois de finalizar, não há mais avaliação pendente
    inicio = navegador.get("/").get_data(as_text=True)
    assert "Avaliação em andamento" not in inicio

    # 6. Consulta por órgão encontra a avaliação
    busca = navegador.get("/", query_string={"orgao": RESPONDENTE["orgao"]}).get_data(as_text=True)
    assert "1 avaliação(ões) encontrada(s)" in busca

    # 7. Dashboard mostra o histórico
    assert "Dashboard de evolução" in navegador.get("/dashboard").get_data(as_text=True)


def test_descartar_apaga_respostas(navegador):
    navegador.post("/respondente", data=RESPONDENTE)
    navegador.post("/api/avaliacoes", json={"pratica_id": 1, "nivel": 3})
    navegador.post("/descartar")
    assert repositorio.ler_tabela("avaliacoes") == []
    assert repositorio.ler_tabela("respondentes_pendentes") == []


def test_cada_navegador_tem_sua_avaliacao(navegador):
    from api import app
    outro = app.test_client()
    navegador.post("/respondente", data=RESPONDENTE)
    navegador.post("/api/avaliacoes", json={"pratica_id": 1, "nivel": 5})
    assert "Avaliação em andamento" not in outro.get("/").get_data(as_text=True)


def test_relatorio_inexistente(navegador):
    resposta = navegador.get("/relatorio/999")
    assert resposta.status_code == 404
    assert "Página não encontrada" in resposta.get_data(as_text=True)
