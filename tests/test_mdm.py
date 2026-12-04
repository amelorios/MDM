"""
Testes (equivalem a server/mdm.test.ts e ao fluxo de finalização).
Rode com:  python -m pytest
"""

import pytest

from mdm import repositorio
from mdm.calculo import (
    calcular_nota_criterio,
    calcular_nota_dimensao,
    calcular_nota_final,
    obter_diagnostico,
)
from mdm.respondente import formatar_sei, validar_respondente
from mdm.resultado import calcular_resultado, finalizar_avaliacao


# ---------------- Cálculos ----------------

def test_media_do_criterio():
    assert calcular_nota_criterio([1, 2, 3, 4, 5]) == 3
    assert calcular_nota_criterio([]) == 0
    assert calcular_nota_criterio([4]) == 4


def test_nivel_zero_fica_fora_da_media():
    assert calcular_nota_criterio([0, 3, 4]) == 3.5
    assert calcular_nota_criterio([0, 0, 0]) == 0
    assert calcular_nota_criterio([0, 1, 0, 5, 0]) == 3


def test_nota_final_ponderada():
    # Governança peso 2, Ambiental peso 1, Social peso 1
    assert calcular_nota_final([4, 2, 2], [2, 1, 1]) == 3.0      # (8 + 2 + 2) / 4
    assert calcular_nota_final([3, 5, 1], [2, 1, 1]) == 3.0      # (6 + 5 + 1) / 4
    assert calcular_nota_final([4, 2, 2]) == pytest.approx(8 / 3)  # sem pesos: média simples
    with pytest.raises(ValueError):
        calcular_nota_final([4, 2], [2, 1, 1])


def test_pesos_das_dimensoes():
    pesos = {d["nome"]: d["peso"] for d in repositorio.ler_tabela("dimensoes")}
    assert pesos == {"1. GOVERNANÇA": 2, "2. AMBIENTAL": 1, "3. SOCIAL": 1}


def test_media_de_dimensao_e_final():
    assert calcular_nota_dimensao([2, 3, 4]) == 3
    assert calcular_nota_dimensao([]) == 0
    assert calcular_nota_final([2, 3, 4]) == 3
    assert calcular_nota_final([]) == 0


@pytest.mark.parametrize("nota, esperado", [
    (5, "Otimizado"), (4.5, "Otimizado"), (4, "Otimizado"),
    (3.5, "Sustentado"), (3, "Sustentado"),
    (2.5, "Básico"), (2, "Básico"),
    (1.9, "Limitado"), (1, "Limitado"), (0, "Limitado"),
])
def test_diagnostico(nota, esperado):
    assert obter_diagnostico(nota) == esperado


# ---------------- Tabelas JSON ----------------

def test_estrutura_do_questionario():
    assert len(repositorio.ler_tabela("dimensoes")) == 3
    assert len(repositorio.ler_tabela("criterios")) == 25
    assert len(repositorio.ler_tabela("praticas")) == 79


def test_codigos_das_praticas():
    praticas = repositorio.ler_tabela("praticas")
    criterios = {c["id"]: c for c in repositorio.ler_tabela("criterios")}
    codigos = [p["codigo"] for p in praticas]
    assert len(set(codigos)) == 79  # nenhum código repetido
    for pratica in praticas:
        criterio = criterios[pratica["criterio_id"]]
        assert pratica["nome"].startswith(pratica["codigo"] + " ")
        assert pratica["codigo"].startswith(criterio["nome"].split()[0] + ".")
        assert pratica["dimensao_id"] == criterio["dimensao_id"]


def test_orgaos():
    orgaos = repositorio.ler_tabela("orgaos")
    assert len(orgaos) == 105
    por_codigo = {o["codigo"]: o for o in orgaos}
    assert por_codigo[31]["sigla"] == "CGDF"
    assert por_codigo[31]["nome"] == "CONTROLADORIA GERAL DO DISTRITO FEDERAL"
    assert por_codigo[1]["sigla"] == "SSP-DF"
    codigos = [o["codigo"] for o in orgaos]
    assert codigos == sorted(codigos)
    for orgao in orgaos:
        assert isinstance(orgao["codigo"], int) and orgao["sigla"] and orgao["nome"]


# ---------------- Resultado completo ----------------

def test_tudo_nota_4_da_otimizado():
    avaliacoes = [{"pratica_id": p["id"], "nivel": 4} for p in repositorio.ler_tabela("praticas")]
    resultado = calcular_resultado(avaliacoes)
    assert resultado["nota_final"] == 4
    assert resultado["diagnostico"] == "Otimizado"
    assert resultado["percentual_conclusao"] == 100
    assert [d["dimensao_nome"] for d in resultado["dimensoes"]] == ["1. GOVERNANÇA", "2. AMBIENTAL", "3. SOCIAL"]


def test_resultado_usa_os_pesos():
    """Governança toda 5, Ambiental e Social todas 1: (2x5 + 1 + 1) / 4 = 3,0 (média simples daria 2,33)."""
    praticas = repositorio.ler_tabela("praticas")
    avaliacoes = [{"pratica_id": p["id"], "nivel": 5 if p["dimensao_id"] == 1 else 1} for p in praticas]
    resultado = calcular_resultado(avaliacoes)
    assert [d["nota"] for d in resultado["dimensoes"]] == [5, 1, 1]
    assert [d["peso"] for d in resultado["dimensoes"]] == [2, 1, 1]
    assert resultado["nota_final"] == 3.0
    assert resultado["diagnostico"] == "Sustentado"


def test_nao_respondido_e_nao_se_aplica():
    # Só a prática 1.1.1 (id 1) com nota 5 e a 1.1.2 (id 2) com "Não se aplica"
    resultado = calcular_resultado([{"pratica_id": 1, "nivel": 5}, {"pratica_id": 2, "nivel": 0}])
    governanca = resultado["dimensoes"][0]
    assert governanca["criterios"][0]["nota"] == 5          # critério 1.1
    assert governanca["nota"] == pytest.approx(5 / 16)      # 16 critérios na dimensão
    assert resultado["praticas_respondidas"] == 2
    assert resultado["total_praticas"] == 79


# ---------------- Respondente ----------------

def test_formatar_e_validar_sei():
    assert formatar_sei("0048000001743202671") == "00480-00001743/2026-71"
    dados = {"name": "Ana", "email": "ana@df.gov.br", "cargo": "Analista",
             "orgao": "31 - CGDF", "processo_sei": "00480-00001743/2026-71"}
    assert validar_respondente(dados) == {}
    assert "email" in validar_respondente({**dados, "email": "ana@"})
    assert "processo_sei" in validar_respondente({**dados, "processo_sei": "123"})


# ---------------- Fluxo com gravação (usa uma pasta temporária) ----------------

def test_fluxo_de_finalizacao(tmp_path, monkeypatch):
    # Copia as tabelas fixas para uma pasta temporária, sem tocar em dados/
    tabelas = {nome: repositorio.ler_tabela(nome) for nome in ("dimensoes", "criterios", "praticas", "orgaos")}
    monkeypatch.setattr(repositorio, "PASTA_DADOS", tmp_path)
    for nome, linhas in tabelas.items():
        repositorio.gravar_tabela(nome, linhas)

    repositorio.salvar_respondente_pendente(7, "Ana", "ana@df.gov.br", "Analista", "31 - CGDF",
                                            "00480-00001743/2026-71")
    repositorio.salvar_avaliacao(7, 2, 3)
    repositorio.salvar_avaliacao(7, 2, 4, "Ata da reunião")  # atualiza, não duplica
    assert len(repositorio.obter_avaliacoes_do_usuario(7)) == 1

    pendente = repositorio.obter_avaliacao_pendente(7)
    assert pendente["respondidas"] == 1
    assert pendente["respondente"]["orgao"] == "31 - CGDF"

    novo_id = finalizar_avaliacao(7, pendente["respondente"])
    salvo = repositorio.obter_resultado_por_id(novo_id)
    assert salvo["avaliacoes_por_pratica"][0]["evidencia"] == "Ata da reunião"
    assert repositorio.obter_resultados_por_orgao("cgdf")[0]["id"] == novo_id
    assert repositorio.obter_avaliacao_pendente(7) is None
    assert repositorio.ler_tabela("respondentes_pendentes") == []
