"""Lê a planilha de avaliação MDM (usado por importar_planilha.py)."""
import re, sys, json
import openpyxl

def limpar(texto):
    texto = str(texto).replace("\n", " - ")
    return re.sub(r"\s+", " ", texto).strip()

def ler(caminho):
    ws = openpyxl.load_workbook(caminho, data_only=True).worksheets[0]
    dims, crits, prats, notas = [], [], [], []
    for linha in range(6, ws.max_row + 1):
        b, c, d = ws[f"B{linha}"].value, ws[f"C{linha}"].value, ws[f"D{linha}"].value
        if b:
            dims.append({"id": len(dims) + 1, "nome": limpar(b), "descricao": None, "ordem": len(dims) + 1})
        if c:
            crits.append({"id": len(crits) + 1, "dimensao_id": dims[-1]["id"], "nome": limpar(c),
                          "descricao": None, "ordem": len(crits) + 1})
        if d:
            nome = limpar(d)
            justificativa = limpar(ws[f"K{linha}"].value or "")
            codigo = justificativa.split(" ")[0] if justificativa else ""
            m = re.match(r"^(\d+(?:\.\d+)*)\s*(.*)$", nome)
            texto = m.group(2)
            # código vem da coluna K (corrige "14.5" -> "1.14.5" da coluna D)
            prats.append({"id": len(prats) + 1, "codigo": codigo, "criterio_id": crits[-1]["id"],
                          "dimensao_id": dims[-1]["id"], "nome": f"{codigo} {texto}", "descricao": None,
                          "nivel_descricoes": None, "ordem": len(prats) + 1})
            notas.append({"codigo": codigo, "auto": ws[f"E{linha}"].value, "externa": ws[f"H{linha}"].value,
                          "justificativa": justificativa[len(codigo):].strip(" -|") or None})
    return dims, crits, prats, notas

