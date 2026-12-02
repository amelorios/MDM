"""
Questionário MDM no terminal.

Como usar:
    python questionario.py

Ele pede seus dados, mostra cada prática, recebe a nota de 0 a 5,
grava tudo em dados/*.json e no final mostra o diagnóstico.
Se você parar no meio (Ctrl+C), as notas ficam salvas e dá para continuar depois.
"""

from mdm import repositorio
from mdm.calculo import NIVEIS_MATURIDADE
from mdm.respondente import formatar_sei, validar_respondente
from mdm.resultado import calcular_resultado_do_usuario, finalizar_avaliacao

USER_ID = 1  # sem login nesta versão: um único usuário local


def perguntar(texto):
    return input(texto).strip()


def escolher_orgao():
    orgaos = repositorio.obter_orgaos()
    while True:
        busca = perguntar("Órgão (digite código, sigla ou parte do nome): ").lower()
        achados = [o for o in orgaos
                   if busca == str(o["codigo"]) or busca in o["sigla"].lower() or busca in o["nome"].lower()]
        if len(achados) == 1:
            orgao = achados[0]
            print(f"  -> {orgao['codigo']} - {orgao['sigla']} - {orgao['nome']}")
            return f"{orgao['codigo']} - {orgao['sigla']}"
        if not achados:
            print("  Nenhum órgão encontrado. Tente de novo.")
        else:
            print("  Vários órgãos encontrados:")
            for orgao in achados[:15]:
                print(f"    {orgao['codigo']:>4}  {orgao['sigla']:<8} {orgao['nome']}")
            print("  Digite o código do órgão desejado.")


def pedir_respondente():
    pendente = repositorio.obter_avaliacao_pendente(USER_ID)
    if pendente and pendente["respondente"]:
        r = pendente["respondente"]
        print(f"\nAvaliação em andamento: {pendente['respondidas']}/{pendente['total_praticas']} "
              f"práticas ({pendente['percentual']}%) - {r['name']}, {r['orgao']}")
        if perguntar("Continuar essa avaliação? (s/n) ").lower() == "s":
            return r
        repositorio.limpar_avaliacoes(USER_ID)

    print("\n=== Identificação do respondente ===")
    while True:
        dados = {
            "name": perguntar("Nome: "),
            "email": perguntar("Email: "),
            "cargo": perguntar("Cargo: "),
            "orgao": escolher_orgao(),
            "processo_sei": formatar_sei(perguntar("Processo SEI (só os números): ")),
        }
        erros = validar_respondente(dados)
        if not erros:
            break
        for mensagem in erros.values():
            print("  Erro:", mensagem)

    repositorio.salvar_respondente_pendente(USER_ID, dados["name"], dados["email"],
                                            dados["cargo"], dados["orgao"], dados["processo_sei"])
    return dados


def responder_praticas():
    ja_respondidas = {a["pratica_id"]: a for a in repositorio.obter_avaliacoes_do_usuario(USER_ID)}
    legenda = "  ".join(f"{n['nivel']}={n['descricao']}" for n in NIVEIS_MATURIDADE)

    for dimensao in repositorio.obter_dimensoes():
        print(f"\n\n######## {dimensao['nome']} ########")
        for criterio in repositorio.obter_criterios_por_dimensao(dimensao["id"]):
            print(f"\n--- {criterio['nome']} ---")
            for pratica in repositorio.obter_praticas_por_criterio(criterio["id"]):
                if pratica["id"] in ja_respondidas:
                    continue
                print(f"\n{pratica['nome']}")
                if pratica.get("nivel_descricoes"):
                    for nivel, texto in pratica["nivel_descricoes"].items():
                        print(f"   [{nivel}] {texto}")
                print("  " + legenda)
                while True:
                    resposta = perguntar("  Nota (0-5): ")
                    if resposta in {"0", "1", "2", "3", "4", "5"}:
                        break
                    print("  Digite um número de 0 a 5.")
                evidencia = perguntar("  Evidência (opcional, Enter para pular): ")
                repositorio.salvar_avaliacao(USER_ID, pratica["id"], int(resposta), evidencia)


def mostrar_resultado(resultado):
    print("\n\n================ RESULTADO MDM ================")
    print(f"Nota final: {resultado['nota_final']:.2f}  ->  {resultado['diagnostico']}")
    print(f"Práticas respondidas: {resultado['praticas_respondidas']}/{resultado['total_praticas']}")
    for dimensao in resultado["dimensoes"]:
        print(f"\n{dimensao['dimensao_nome']}: {dimensao['nota']:.2f} ({dimensao['diagnostico']})")
        for criterio in dimensao["criterios"]:
            print(f"   {criterio['nota']:.2f}  {criterio['criterio_nome']}")


def main():
    print("MDM - Modelo Distrital de Maturidade em Governança Pública")
    respondente = pedir_respondente()
    try:
        responder_praticas()
    except KeyboardInterrupt:
        print("\n\nInterrompido. Suas notas foram salvas; rode de novo para continuar.")
        return
    mostrar_resultado(calcular_resultado_do_usuario(USER_ID))
    novo_id = finalizar_avaliacao(USER_ID, respondente)
    print(f"\nAvaliação finalizada e gravada em dados/resultados.json (id {novo_id}).")


if __name__ == "__main__":
    main()
