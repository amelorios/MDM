"""
Lê a estrutura do modelo MDM (dimensões, critérios e práticas) de uma
planilha no formato do CBMDF ("Avaliação_evidências_CBMDF.xlsx"):

    Linha 1:   A1 = DIMENSÃO   B1 = CRITÉRIO   C1 = PRÁTICAS
    Linha 2+:  coluna A = dimensão, coluna B = critério, coluna C = prática

As células de dimensão e critério podem estar mescladas: a planilha só tem
valor na primeira linha de cada grupo, e as linhas de baixo ficam vazias.
Cada prática começa pelo código, ex.: "1.1.1 Funcionamento do Comitê...".
"""

import re
import unicodedata

import openpyxl

CABECALHO = {"A": "DIMENSAO", "B": "CRITERIO", "C": "PRATICAS"}


def limpar(texto):
    """Junta quebras de linha com " - " e tira espaços repetidos."""
    texto = str(texto).replace("\n", " - ")
    return re.sub(r"\s+", " ", texto).strip()


def _sem_acento(texto):
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().upper().strip()


def _conferir_formato(ws):
    """Recusa a planilha se ela não estiver no formato do CBMDF."""
    for coluna, esperado in CABECALHO.items():
        if _sem_acento(ws[f"{coluna}1"].value or "") != esperado:
            raise ValueError(
                "A planilha não está no formato do CBMDF. A linha 1 precisa ter "
                "A1 = DIMENSÃO, B1 = CRITÉRIO e C1 = PRÁTICAS "
                f"(em {coluna}1 está: {ws[f'{coluna}1'].value!r})."
            )


def _separar_codigo(texto):
    """"1.2.3 Texto da prática" -> ("1.2.3", "Texto da prática")"""
    m = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.*)$", texto)
    if not m:
        raise ValueError(f"Prática sem número no começo: {texto!r}")
    return m.group(1), m.group(2)


def ler(caminho):
    """Lê a planilha e devolve (dimensoes, criterios, praticas), prontos para os JSON."""
    ws = openpyxl.load_workbook(caminho, data_only=True).worksheets[0]
    _conferir_formato(ws)

    dimensoes, criterios, praticas = [], [], []
    for linha in range(2, ws.max_row + 1):
        dim, crit, prat = ws[f"A{linha}"].value, ws[f"B{linha}"].value, ws[f"C{linha}"].value

        if dim and str(dim).strip():
            dimensoes.append({"id": len(dimensoes) + 1, "nome": limpar(dim), "descricao": None,
                              "ordem": len(dimensoes) + 1})
        if crit and str(crit).strip():
            if not dimensoes:
                raise ValueError(f"Linha {linha}: critério antes da primeira dimensão.")
            criterios.append({"id": len(criterios) + 1, "dimensao_id": dimensoes[-1]["id"], "nome": limpar(crit),
                              "descricao": None, "ordem": len(criterios) + 1})
        if prat and str(prat).strip():
            if not criterios:
                raise ValueError(f"Linha {linha}: prática antes do primeiro critério.")
            criterio = criterios[-1]
            codigo, texto = _separar_codigo(limpar(prat))
            if not codigo.startswith(criterio["nome"].split(" ")[0] + "."):
                raise ValueError(f"Linha {linha}: a prática {codigo} não pertence ao critério {criterio['nome']!r}.")
            praticas.append({"id": len(praticas) + 1, "codigo": codigo, "criterio_id": criterio["id"],
                             "dimensao_id": criterio["dimensao_id"], "nome": f"{codigo} {texto}",
                             "descricao": None, "nivel_descricoes": None, "ordem": len(praticas) + 1})

    if not praticas:
        raise ValueError("Nenhuma prática encontrada na planilha.")
    return dimensoes, criterios, praticas
