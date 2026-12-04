"""
Atualiza o modelo MDM (dimensões, critérios e práticas) a partir de uma
planilha no formato do CBMDF ("Avaliação_evidências_CBMDF.xlsx").

Uso:
    pip install openpyxl
    python scripts/importar_planilha.py "Avaliação_evidências_CBMDF.xlsx" CBMDF-2027

O segundo argumento é o nome da nova versão do modelo (sem espaços).

O formato da planilha está descrito em scripts/ler_planilha.py.
Depois de importar, revise dados/kpas.json: cada prática precisa estar em
uma única KPA (o teste tests/test_matriz.py avisa o que falta).

Quando o sistema iniciar com o modelo novo, as avaliações em andamento são
descartadas, com cópia de segurança (veja mdm/migracao.py). As avaliações já
finalizadas não mudam.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ler_planilha import ler  # noqa: E402

PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"


def gravar(nome, conteudo):
    with open(PASTA_DADOS / f"{nome}.json", "w", encoding="utf-8") as arquivo:
        json.dump(conteudo, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")


def main():
    if len(sys.argv) != 3 or not re.fullmatch(r"[A-Za-z0-9_.-]+", sys.argv[2]):
        print(__doc__)
        sys.exit(1)
    planilha, nova_versao = sys.argv[1], sys.argv[2]
    dimensoes, criterios, praticas = ler(planilha)

    modelo_atual = json.loads((PASTA_DADOS / "modelo.json").read_text(encoding="utf-8"))
    if modelo_atual["versao"] == nova_versao:
        sys.exit(f"O modelo atual já se chama {nova_versao}. Escolha outro nome de versão.")

    # A planilha não traz os pesos das dimensões: mantém os atuais, pelo nome da dimensão
    pesos = {d["nome"]: d.get("peso", 1) for d in json.loads((PASTA_DADOS / "dimensoes.json").read_text(encoding="utf-8"))}
    for dimensao in dimensoes:
        if dimensao["nome"] not in pesos:
            print(f"Atenção: a dimensão {dimensao['nome']!r} é nova e ficou com peso 1. "
                  "Ajuste o campo \"peso\" em dados/dimensoes.json se precisar.")
        dimensao["peso"] = pesos.get(dimensao["nome"], 1)

    # Preserva textos de níveis já preenchidos, para práticas com o mesmo texto
    antigas = json.loads((PASTA_DADOS / "praticas.json").read_text(encoding="utf-8"))
    niveis_por_texto = {p["nome"].split(" ", 1)[1]: p["nivel_descricoes"] for p in antigas if p.get("nivel_descricoes")}
    for pratica in praticas:
        pratica["nivel_descricoes"] = niveis_por_texto.get(pratica["nome"].split(" ", 1)[1])

    gravar("dimensoes", dimensoes)
    gravar("criterios", criterios)
    gravar("praticas", praticas)
    gravar("modelo", {"versao": nova_versao, "planilha": Path(planilha).name,
                      "importado_em": date.today().isoformat()})
    print(f"Modelo {nova_versao}: {len(dimensoes)} dimensões, {len(criterios)} critérios e "
          f"{len(praticas)} práticas.")


if __name__ == "__main__":
    main()
