"""
Atualiza dados/dimensoes.json, criterios.json e praticas.json a partir da
planilha de avaliação MDM (ex.: "Avaliação MDM SEEC 2026.xlsx").

Uso:
    pip install openpyxl
    python scripts/importar_planilha.py "caminho/da/planilha.xlsx"

A planilha precisa ter, a partir da linha 6: coluna B = dimensão,
C = critério, D = prática e K = código da prática (ex.: "1.1.1").
Atenção: os ids são renumerados (1, 2, 3...), então apague
dados/avaliacoes.json se ele tiver notas de uma lista antiga de práticas.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ler_planilha import ler  # noqa: E402

PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"


def gravar(nome, linhas):
    with open(PASTA_DADOS / f"{nome}.json", "w", encoding="utf-8") as arquivo:
        json.dump(linhas, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    dimensoes, criterios, praticas, _notas = ler(sys.argv[1])

    # Preserva textos de níveis que já tenham sido preenchidos, pelo código da prática
    antigas = {p.get("codigo"): p for p in json.loads((PASTA_DADOS / "praticas.json").read_text(encoding="utf-8"))}
    for pratica in praticas:
        anterior = antigas.get(pratica["codigo"])
        if anterior and anterior.get("nivel_descricoes"):
            pratica["nivel_descricoes"] = anterior["nivel_descricoes"]

    gravar("dimensoes", dimensoes)
    gravar("criterios", criterios)
    gravar("praticas", praticas)
    print(f"{len(dimensoes)} dimensões, {len(criterios)} critérios e {len(praticas)} práticas gravados.")


if __name__ == "__main__":
    main()
