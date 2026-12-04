"""
Telas do sistema (equivalem às páginas React de client/src/pages/).

  /                   Home.tsx            início, avaliação pendente, consulta por órgão
  /respondente        RespondentInfo.tsx  dados de quem responde
  /questionario       Questionnaire.tsx   práticas de cada dimensão, nota 0 a 5
  /resultados         Results.tsx         resultado parcial (antes de finalizar)
  /dashboard          Dashboard.tsx       evolução das minhas avaliações + matriz de KPAs
  /relatorio/<id>     ReportView.tsx      relatório completo de uma avaliação + matriz de KPAs
"""

from collections import Counter
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from . import repositorio
from .calculo import NIVEIS_MATURIDADE, obter_cor_diagnostico
from .modelo import e_versao_atual, versao_do_resultado
from .graficos import grafico_barras, grafico_linha
from .matriz import CORES_NIVEL as CORES_NIVEL_MATRIZ, SITUACOES as SITUACOES_KPA, calcular_matriz
from .respondente import validar_respondente
from .resultado import calcular_resultado_do_usuario, finalizar_avaliacao
from .usuario import email_logado, link_sair, login_google_ativo, usuario_atual

paginas = Blueprint("paginas", __name__)

CAMPOS_RESPONDENTE = ("name", "email", "cargo", "orgao", "processo_sei")


# ---------------------------------------------------------------------
# Filtros usados nos templates HTML, por exemplo: {{ 3.5 | nota }}
# ---------------------------------------------------------------------

@paginas.app_template_filter("nota")
def filtro_nota(valor):
    """3.5 -> "3,50" """
    return f"{float(valor or 0):.2f}".replace(".", ",")


@paginas.app_template_filter("data")
def filtro_data(texto):
    """"2026-12-03T08:41:00" -> "03/12/2026" """
    return datetime.fromisoformat(texto).strftime("%d/%m/%Y") if texto else ""


@paginas.app_template_filter("data_hora")
def filtro_data_hora(texto):
    """"2026-12-03T08:41:00" -> "03/12/2026 às 08:41" """
    return datetime.fromisoformat(texto).strftime("%d/%m/%Y às %H:%M") if texto else ""


@paginas.app_template_filter("cor")
def filtro_cor(diagnostico):
    return obter_cor_diagnostico(diagnostico)


@paginas.app_context_processor
def dados_para_todas_as_telas():
    cores_nivel = {0: "#94a3b8", 1: "#ef4444", 2: "#f97316", 3: "#f59e0b", 4: "#3b82f6", 5: "#10b981"}
    return {"NIVEIS": NIVEIS_MATURIDADE, "COR_NIVEL": cores_nivel,
            "COR_NIVEL_MATRIZ": CORES_NIVEL_MATRIZ, "SITUACOES_KPA": SITUACOES_KPA,
            "NOME_NIVEL": {n["nivel"]: n["descricao"] for n in NIVEIS_MATURIDADE},
            "login_google": login_google_ativo(), "email_logado": email_logado(), "link_sair": link_sair()}


@paginas.app_errorhandler(404)
def nao_encontrado(erro):
    """Página 404 amigável (na API, devolve JSON)."""
    if request.path.startswith("/api/"):
        return {"erro": "Não encontrado"}, 404
    return render_template("404.html"), 404


# ---------------------------------------------------------------------
# Início
# ---------------------------------------------------------------------

@paginas.get("/")
def inicio():
    user_id = usuario_atual()
    orgao = request.args.get("orgao", "").strip()
    encontrados = []
    if orgao:
        encontrados = [r for r in repositorio.obter_todos_resultados() if r.get("orgao") == orgao]
    return render_template(
        "inicio.html",
        pendente=repositorio.obter_avaliacao_pendente(user_id),
        orgaos=repositorio.obter_orgaos(),
        orgao_buscado=orgao,
        encontrados=encontrados,
    )


@paginas.post("/descartar")
def descartar():
    """Apaga a avaliação em andamento e começa uma nova."""
    user_id = usuario_atual()
    repositorio.limpar_avaliacoes(user_id)
    repositorio.apagar_respondente_pendente(user_id)
    flash("A avaliação anterior foi descartada.", "info")
    return redirect(url_for("paginas.respondente"))


# ---------------------------------------------------------------------
# Dados do respondente
# ---------------------------------------------------------------------

@paginas.route("/respondente", methods=["GET", "POST"])
def respondente():
    user_id = usuario_atual()
    salvo = repositorio.obter_respondente_pendente(user_id) or {}
    erros = {}

    if request.method == "POST":
        dados = {campo: request.form.get(campo, "").strip() for campo in CAMPOS_RESPONDENTE}
        erros = validar_respondente(dados)
        if not erros:
            repositorio.salvar_respondente_pendente(user_id, dados["name"], dados["email"], dados["cargo"],
                                                    dados["orgao"], dados["processo_sei"])
            return redirect(url_for("paginas.questionario"))
    else:
        dados = {campo: salvo.get(campo) or "" for campo in CAMPOS_RESPONDENTE}
        if not dados["email"] and email_logado():
            dados["email"] = email_logado()  # já vem preenchido com o e-mail do login Google

    return render_template(
        "respondente.html",
        dados=dados,
        erros=erros,
        orgaos=repositorio.obter_orgaos(),
        continuando=bool(repositorio.obter_avaliacao_pendente(user_id)),
    )


# ---------------------------------------------------------------------
# Questionário
# ---------------------------------------------------------------------

@paginas.get("/questionario")
def questionario():
    user_id = usuario_atual()
    respondente_salvo = repositorio.obter_respondente_pendente(user_id)
    if not respondente_salvo:
        return redirect(url_for("paginas.respondente"))

    dimensoes = repositorio.obter_dimensoes()
    indice = request.args.get("d", "0")
    indice = int(indice) if indice.isdigit() else 0
    indice = min(indice, len(dimensoes) - 1)
    dimensao = dimensoes[indice]

    criterios = []
    for criterio in repositorio.obter_criterios_por_dimensao(dimensao["id"]):
        criterios.append({**criterio, "praticas": repositorio.obter_praticas_por_criterio(criterio["id"])})

    avaliacoes = {a["pratica_id"]: a for a in repositorio.obter_avaliacoes_do_usuario(user_id)}
    return render_template(
        "questionario.html",
        respondente=respondente_salvo,
        dimensoes=dimensoes,
        indice=indice,
        dimensao=dimensao,
        criterios=criterios,
        avaliacoes=avaliacoes,
        total_praticas=len(repositorio.ler_tabela("praticas")),
    )


@paginas.post("/finalizar")
def finalizar():
    user_id = usuario_atual()
    respondente_salvo = repositorio.obter_respondente_pendente(user_id)
    if not respondente_salvo:
        return redirect(url_for("paginas.respondente"))
    if not repositorio.obter_avaliacoes_do_usuario(user_id):
        flash("Nenhuma prática foi respondida. Responda ao menos uma prática antes de finalizar.", "erro")
        return redirect(url_for("paginas.questionario"))

    novo_id = finalizar_avaliacao(user_id, respondente_salvo)
    flash("Avaliação finalizada com sucesso!", "sucesso")
    return redirect(url_for("paginas.relatorio", resultado_id=novo_id))


# ---------------------------------------------------------------------
# Resultado parcial e dashboard
# ---------------------------------------------------------------------

@paginas.get("/resultados")
def resultados():
    resultado = calcular_resultado_do_usuario(usuario_atual())
    if resultado["praticas_respondidas"] == 0:
        return render_template("vazio.html", titulo="Nenhum resultado disponível",
                               texto="Responda ao menos uma prática para ver o resultado.")
    barras = grafico_barras([(_sem_numero(d["dimensao_nome"]), d["nota"]) for d in resultado["dimensoes"]])
    distribuicao = Counter(a["nivel"] for a in resultado["avaliacoes_por_pratica"])
    return render_template("resultados.html", r=resultado, grafico=barras, distribuicao=distribuicao)


@paginas.get("/dashboard")
def dashboard():
    meus = sorted(repositorio.obter_resultados_do_usuario(usuario_atual()), key=lambda r: (r["created_at"], r["id"]))
    if not meus:
        return render_template("vazio.html", titulo="Nenhum resultado disponível",
                               texto="Finalize uma avaliação para ver o dashboard.")
    linha = grafico_linha([(filtro_data(r["created_at"]), r["nota_final"]) for r in meus])
    # Matriz de KPAs de cada avaliação (a última aparece completa na tela)
    matrizes = {r["id"]: calcular_matriz(r.get("avaliacoes_por_pratica") or [], versao_do_resultado(r)) for r in meus}
    return render_template("dashboard.html", resultados=meus, grafico=linha,
                           evolucao=meus[-1]["nota_final"] - meus[0]["nota_final"],
                           matrizes=matrizes, matriz=matrizes[meus[-1]["id"]])


# ---------------------------------------------------------------------
# Relatório completo
# ---------------------------------------------------------------------

def _sem_numero(nome):
    """"1. GOVERNANÇA" -> "GOVERNANÇA" """
    return nome.split(". ", 1)[-1]


def _prefixo(nome):
    """"1.14 Gestão de Riscos" -> "1" """
    return nome.split(".")[0]


@paginas.get("/relatorio/<int:resultado_id>")
def relatorio(resultado_id):
    r = repositorio.obter_resultado_por_id(resultado_id)
    if r is None:
        abort(404)

    por_dimensao = r.get("resultados_por_dimensao") or {}
    por_criterio = r.get("resultados_por_criterio") or {}
    praticas = r.get("avaliacoes_por_pratica") or []

    # Agrupa as práticas: {dimensão: {critério: [práticas]}}
    agrupado = {}
    for p in praticas:
        agrupado.setdefault(p["dimensao_nome"], {}).setdefault(p["criterio_nome"], []).append(p)

    dimensoes = []
    for nome, valor in por_dimensao.items():
        criterios = [(c, v["nota"]) for c, v in por_criterio.items() if _prefixo(c) == _prefixo(nome)]
        dimensoes.append({
            "nome": nome, "nota": valor["nota"], "diagnostico": valor["diagnostico"], "peso": valor.get("peso"),
            "criterios": criterios, "praticas": agrupado.get(nome, {}),
            "total_praticas": sum(len(lista) for lista in agrupado.get(nome, {}).values()),
        })

    # Evolução: avaliações do mesmo órgão até a data deste relatório
    historico = sorted(
        (x for x in repositorio.obter_todos_resultados()
         if x.get("orgao") == r.get("orgao") and x["created_at"] <= r["created_at"]),
        key=lambda x: (x["created_at"], x["id"]),
    )

    return render_template(
        "relatorio.html",
        r=r,
        matriz=calcular_matriz(praticas, versao_do_resultado(r)),
        modelo_anterior=not e_versao_atual(versao_do_resultado(r)),
        dimensoes=dimensoes,
        por_criterio=por_criterio,
        total_praticas_avaliadas=len(praticas),
        distribuicao=Counter(p["nivel"] for p in praticas),
        historico=historico,
        grafico_historico=grafico_linha([(filtro_data(x["created_at"]), x["nota_final"]) for x in historico]),
        grafico_dimensoes=grafico_barras([(_sem_numero(d["nome"]), d["nota"]) for d in dimensoes]),
    )
