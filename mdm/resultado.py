"""
Cálculo do resultado completo de uma avaliação (equivale a server/mdm.ts)
e montagem do registro que é gravado em resultados.json (o que a tela
Questionnaire.tsx fazia antes de chamar saveResultado).
"""

from . import repositorio
from .modelo import versao_atual
from .calculo import (
    calcular_nota_criterio,
    calcular_nota_dimensao,
    calcular_nota_final,
    obter_diagnostico,
)


def _eh_cabecalho(nome):
    """
    A planilha original tinha linhas de cabeçalho ("DIMENSAO", "CRITERIO")
    que foram parar no banco. Os JSON não as têm, mas o filtro fica aqui
    por segurança, aceitando o nome com e sem acento.
    """
    nome = nome.upper()
    return nome in ("DIMENSAO", "DIMENSÃO", "CRITERIO", "CRITÉRIO", "PRATICAS", "PRÁTICAS")


def calcular_resultado(avaliacoes):
    """
    Recebe a lista de avaliações (notas) de um usuário e devolve um
    dicionário com a nota final, o diagnóstico e o detalhe por dimensão.
    """
    # Para achar rápido a nota de cada prática: {pratica_id: avaliacao}
    nota_por_pratica = {a["pratica_id"]: a for a in avaliacoes}

    resultados_dimensoes = []
    notas_dimensoes = []
    pesos_dimensoes = []
    avaliacoes_por_pratica = []
    total_praticas = 0
    praticas_respondidas = 0

    for dimensao in repositorio.obter_dimensoes():
        if _eh_cabecalho(dimensao["nome"]):
            continue

        resultados_criterios = []
        notas_criterios = []

        for criterio in repositorio.obter_criterios_por_dimensao(dimensao["id"]):
            if _eh_cabecalho(criterio["nome"]):
                continue

            praticas = repositorio.obter_praticas_por_criterio(criterio["id"])
            total_praticas += len(praticas)

            notas_praticas = []
            for pratica in praticas:
                avaliacao = nota_por_pratica.get(pratica["id"])
                if avaliacao is None:
                    continue  # prática ainda não respondida
                notas_praticas.append(avaliacao["nivel"])
                praticas_respondidas += 1
                avaliacoes_por_pratica.append({
                    "pratica_codigo": pratica.get("codigo"),
                    "pratica_nome": pratica["nome"],
                    "criterio_nome": criterio["nome"],
                    "dimensao_nome": dimensao["nome"],
                    "nivel": avaliacao["nivel"],
                    "evidencia": avaliacao.get("evidencia"),
                })

            nota_criterio = calcular_nota_criterio(notas_praticas)
            notas_criterios.append(nota_criterio)
            resultados_criterios.append({
                "criterio_id": criterio["id"],
                "criterio_nome": criterio["nome"],
                "nota": nota_criterio,
            })

        nota_dimensao = calcular_nota_dimensao(notas_criterios)
        notas_dimensoes.append(nota_dimensao)
        pesos_dimensoes.append(dimensao.get("peso", 1))
        resultados_dimensoes.append({
            "dimensao_id": dimensao["id"],
            "dimensao_nome": dimensao["nome"],
            "peso": dimensao.get("peso", 1),
            "nota": nota_dimensao,
            "diagnostico": obter_diagnostico(nota_dimensao),
            "criterios": resultados_criterios,
        })

    nota_final = calcular_nota_final(notas_dimensoes, pesos_dimensoes)
    percentual = praticas_respondidas / total_praticas * 100 if total_praticas else 0

    return {
        "nota_final": nota_final,
        "diagnostico": obter_diagnostico(nota_final),
        "dimensoes": resultados_dimensoes,
        "total_praticas": total_praticas,
        "praticas_respondidas": praticas_respondidas,
        "percentual_conclusao": percentual,
        "avaliacoes_por_pratica": avaliacoes_por_pratica,
    }


def calcular_resultado_do_usuario(user_id):
    return calcular_resultado(repositorio.obter_avaliacoes_do_usuario(user_id))


def finalizar_avaliacao(user_id, respondente):
    """
    Calcula o resultado, grava em resultados.json e apaga o respondente
    pendente. "respondente" é um dicionário com name, email, cargo,
    orgao e processo_sei. Devolve o id do resultado gravado.
    """
    resultado = calcular_resultado_do_usuario(user_id)

    por_dimensao = {}
    por_criterio = {}
    for dimensao in resultado["dimensoes"]:
        por_dimensao[dimensao["dimensao_nome"]] = {
            "nota": dimensao["nota"],
            "diagnostico": dimensao["diagnostico"],
            "peso": dimensao["peso"],
        }
        for criterio in dimensao["criterios"]:
            por_criterio[criterio["criterio_nome"]] = {"nota": criterio["nota"]}

    registro = {
        "user_id": user_id,
        "modelo_versao": versao_atual(),  # em qual modelo MDM a avaliação foi feita
        "respondent_name": respondente.get("name"),
        "respondent_email": respondente.get("email"),
        "respondent_cargo": respondente.get("cargo"),
        "orgao": respondente.get("orgao"),
        "processo_sei": respondente.get("processo_sei"),
        # O banco guardava 4 e 2 casas decimais
        "nota_final": round(resultado["nota_final"], 4),
        "diagnostico": resultado["diagnostico"],
        "resultados_por_dimensao": por_dimensao,
        "resultados_por_criterio": por_criterio,
        "avaliacoes_por_pratica": resultado["avaliacoes_por_pratica"],
        "total_praticas": resultado["total_praticas"],
        "praticas_respondidas": resultado["praticas_respondidas"],
        "percentual_conclusao": round(resultado["percentual_conclusao"], 2),
    }
    novo_id = repositorio.salvar_resultado(registro)
    repositorio.apagar_respondente_pendente(user_id)
    return novo_id
