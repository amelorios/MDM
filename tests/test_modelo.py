"""
Testes do modelo MDM do CBMDF: conteúdo, leitura da planilha (só o formato
CBMDF) e o que acontece com as avaliações quando o modelo muda.
Rode com:  python -m pytest
"""

import sys
from pathlib import Path

import openpyxl
import pytest

from mdm import migracao, repositorio
from mdm.modelo import versao_atual

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from ler_planilha import ler  # noqa: E402


# ---------------- O modelo em uso (planilha do CBMDF) ----------------

def test_modelo_atual_e_o_do_cbmdf():
    assert versao_atual() == "CBMDF-2026"
    dimensoes = repositorio.ler_tabela("dimensoes")
    criterios = repositorio.ler_tabela("criterios")
    praticas = repositorio.ler_tabela("praticas")
    assert [d["nome"] for d in dimensoes] == ["1. GOVERNANÇA", "2. AMBIENTAL", "3. SOCIAL"]
    por_dimensao = [sum(1 for c in criterios if c["dimensao_id"] == d["id"]) for d in dimensoes]
    assert por_dimensao == [16, 4, 5]
    assert len(praticas) == 79
    # Algumas práticas conferidas com o texto exato da planilha
    nomes = {p["codigo"]: p["nome"] for p in praticas}
    assert nomes["1.1.1"] == "1.1.1 Funcionamento do Comitê Interno de Governança Pública - CIG."
    assert nomes["1.13.5"] == "1.13.5 Implementação da Política de Segurança da Informação e Comunicação (POSIC)."
    assert nomes["3.5.4"].startswith("3.5.4 Índice de afastamentos por causas relacionadas à saúde mental")
    assert criterios[0]["nome"] == "1.1 Mecanismos de Liderança - Comitê Interno de Governança Pública - CIG"


# ---------------- Leitura da planilha (formato CBMDF) ----------------

def _planilha(caminho, linhas, cabecalho=("DIMENSÃO", "CRITÉRIO", "PRÁTICAS"), linha_cabecalho=1, coluna=1):
    """Cria uma planilha como a do CBMDF, com dimensão mesclada."""
    wb = openpyxl.Workbook()
    ws = wb.active
    cols = [openpyxl.utils.get_column_letter(coluna + i) for i in range(3)]
    for col, titulo in zip(cols, cabecalho):
        ws[f"{col}{linha_cabecalho}"] = titulo
    for i, (dim, crit, prat) in enumerate(linhas, start=linha_cabecalho + 1):
        if dim:
            ws[f"{cols[0]}{i}"] = dim
        if crit:
            ws[f"{cols[1]}{i}"] = crit
        ws[f"{cols[2]}{i}"] = prat
    ws.merge_cells(f"{cols[0]}{linha_cabecalho + 1}:{cols[0]}{linha_cabecalho + 3}")
    wb.save(caminho)
    return caminho


LINHAS = [
    ("1. GOVERNANÇA", "1.1 Liderança\nComitê", "1.1.1  Primeira prática."),
    (None, None, "1.1.2 Segunda prática"),
    (None, "1.2 Área", "1.2.1 Terceira prática"),
    ("2. AMBIENTAL", "2.1 Ambiental", "2.1.1 Prática ambiental"),
]


def test_ler_planilha_cbmdf(tmp_path):
    dimensoes, criterios, praticas = ler(_planilha(tmp_path / "p.xlsx", LINHAS))
    assert [d["nome"] for d in dimensoes] == ["1. GOVERNANÇA", "2. AMBIENTAL"]
    assert criterios[0]["nome"] == "1.1 Liderança - Comitê"
    assert [p["codigo"] for p in praticas] == ["1.1.1", "1.1.2", "1.2.1", "2.1.1"]
    assert praticas[0]["nome"] == "1.1.1 Primeira prática."
    assert praticas[3]["dimensao_id"] == 2 and praticas[3]["criterio_id"] == 3


def test_planilha_em_outro_formato_e_recusada(tmp_path):
    # Cabeçalho na linha 5, a partir da coluna B (formato de outras planilhas)
    outra = _planilha(tmp_path / "outra.xlsx", LINHAS, linha_cabecalho=5, coluna=2)
    with pytest.raises(ValueError, match="formato do CBMDF"):
        ler(outra)
    # Colunas em outra ordem
    trocada = _planilha(tmp_path / "trocada.xlsx", LINHAS, cabecalho=("CRITÉRIO", "DIMENSÃO", "PRÁTICAS"))
    with pytest.raises(ValueError, match="formato do CBMDF"):
        ler(trocada)


def test_pratica_no_criterio_errado_e_recusada(tmp_path):
    errada = _planilha(tmp_path / "e.xlsx", [("1. GOVERNANÇA", "1.1 Liderança", "1.2.1 Fora do lugar")])
    with pytest.raises(ValueError, match="não pertence ao critério"):
        ler(errada)


# ---------------- Avaliações quando o modelo muda ----------------

@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(repositorio, "PASTA_DADOS", tmp_path)
    return tmp_path


def test_modelo_novo_descarta_avaliacoes_em_andamento_com_copia(pasta):
    repositorio.salvar_respondente_pendente("ana@df.gov.br", "Ana", "ana@df.gov.br", "Analista",
                                            "CORPO DE BOMBEIROS MILITAR DO DISTRITO FEDERAL", "00480-00001743/2026-71")
    repositorio.salvar_avaliacao("ana@df.gov.br", 1, 4)
    repositorio.salvar_avaliacao("bruno@df.gov.br", 2, 3)
    resultado_id = repositorio.salvar_resultado({"user_id": "ana@df.gov.br", "nota_final": 3.0})

    resumo = migracao.migrar_avaliacoes()

    assert resumo == {"de": "MODELO-ANTERIOR", "para": "CBMDF-2026", "descartadas": 2, "usuarios": 2}
    assert repositorio.ler_tabela("avaliacoes") == []
    assert len(repositorio.ler_tabela("avaliacoes_backup_MODELO-ANTERIOR")) == 2  # cópia de segurança
    assert repositorio.obter_respondente_pendente("ana@df.gov.br")["name"] == "Ana"  # dados mantidos
    assert repositorio.obter_resultado_por_id(resultado_id)["nota_final"] == 3.0  # finalizadas intactas
    assert (pasta / ".modelo_versao").read_text().strip() == "CBMDF-2026"
    # Na segunda vez não faz nada
    repositorio.salvar_avaliacao("ana@df.gov.br", 1, 5)
    assert migracao.migrar_avaliacoes() is None
    assert len(repositorio.ler_tabela("avaliacoes")) == 1


def test_sem_avaliacoes_so_marca_a_versao(pasta):
    assert migracao.migrar_avaliacoes() is None
    assert (pasta / ".modelo_versao").read_text().strip() == "CBMDF-2026"


def test_resultado_guarda_a_versao_do_modelo(pasta):
    from mdm.resultado import finalizar_avaliacao
    repositorio.salvar_avaliacao("ana@df.gov.br", 1, 4)
    novo = finalizar_avaliacao("ana@df.gov.br", {"name": "Ana", "orgao": "CBMDF"})
    assert repositorio.obter_resultado_por_id(novo)["modelo_versao"] == "CBMDF-2026"


def test_relatorio_de_modelo_anterior_abre_sem_matriz(pasta, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "teste")
    antigo = {
        "user_id": 1, "respondent_name": "Ana", "orgao": "CBMDF", "nota_final": 4.0, "diagnostico": "Otimizado",
        "resultados_por_dimensao": {"1. GOVERNANÇA": {"nota": 4.0, "diagnostico": "Otimizado"}},
        "resultados_por_criterio": {"1.1 Liderança": {"nota": 4.0}}, "total_praticas": 90,
        "praticas_respondidas": 1, "percentual_conclusao": 1.1,
        "avaliacoes_por_pratica": [{"pratica_nome": "1.1.1 Prática antiga", "criterio_nome": "1.1 Liderança",
                                    "dimensao_nome": "1. GOVERNANÇA", "nivel": 4, "evidencia": "Ata"}],
    }
    novo_id = repositorio.salvar_resultado(antigo)
    from api import app
    resposta = app.test_client().get(f"/relatorio/{novo_id}")
    html = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "modelo MDM anterior" in html
    assert "1.1.1 Prática antiga" in html  # notas da época continuam no relatório
    assert "Matriz de KPAs do MDM" not in html
    assert "antes dos pesos por dimensão" in html  # nota antiga foi média simples
