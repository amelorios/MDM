"""
Sistema web do MDM: telas + API (equivale a server/routers.ts e client/).

Como usar:
    pip install -r requirements.txt
    python api.py
Depois abra http://localhost:5000 no navegador.

O sistema original usa login OAuth (Manus). Aqui, cada navegador recebe
um número de usuário guardado num cookie (veja mdm/usuario.py). Nas rotas
da API também dá para informar o usuário pelo cabeçalho HTTP "X-User-Id".
"""

import os
import secrets
from datetime import timedelta

from flask import Flask, abort, g, jsonify, render_template, request

from mdm import repositorio
from mdm.migracao import migrar_avaliacoes
from mdm.paginas import paginas
from mdm.respondente import validar_respondente
from mdm.resultado import calcular_resultado_do_usuario, finalizar_avaliacao
from mdm.usuario import (CABECALHO_IAP, AcessoNegado, login_google_ativo, usuario_atual,
                         verificar_cracha)


def chave_secreta():
    """
    Chave que assina o cookie da sessão. Vem da variável de ambiente
    SECRET_KEY ou, se ela não existir, de um arquivo na pasta de dados
    (criado na primeira vez). Assim a chave não muda quando o Cloud Run
    reinicia, e ninguém perde a avaliação em andamento.
    """
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    arquivo = repositorio.PASTA_DADOS / ".chave_secreta"
    if not arquivo.exists():
        repositorio.PASTA_DADOS.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(secrets.token_hex(32), encoding="utf-8")
    return arquivo.read_text(encoding="utf-8").strip()


app = Flask(__name__)
app.json.ensure_ascii = False  # mostra acentos normalmente
app.secret_key = chave_secreta()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=31)
app.register_blueprint(paginas)  # as telas (mdm/paginas.py)

# Se o modelo MDM mudou desde a última vez, ajusta as avaliações em andamento
migrar_avaliacoes()


@app.before_request
def conferir_login():
    """Com login Google ligado, todo acesso precisa de um crachá válido do IAP."""
    if login_google_ativo() and request.endpoint != "static":  # o CSS não tem dados, fica liberado
        g.email = verificar_cracha(request.headers.get(CABECALHO_IAP))


@app.errorhandler(AcessoNegado)
def acesso_negado(erro):
    app.logger.warning("Acesso negado: %s", erro)
    if request.path.startswith("/api/"):
        return jsonify({"erro": "Acesso negado"}), 403
    return render_template("acesso_negado.html"), 403


def usuario_logado():
    """
    Usuário das rotas da API. Com login Google, é sempre o e-mail de quem entrou.
    Sem login (testes no computador), aceita o cabeçalho X-User-Id ou usa o cookie.
    """
    if login_google_ativo():
        return usuario_atual()
    valor = request.headers.get("X-User-Id", "")
    if valor:
        if not valor.isdigit():
            abort(401, "X-User-Id precisa ser um número")
        return int(valor)
    return usuario_atual()


# ---------------- Rotas públicas ----------------

@app.get("/api/dimensoes")
def dimensoes():
    return jsonify(repositorio.obter_dimensoes())


@app.get("/api/dimensoes/<int:dimensao_id>/criterios")
def criterios(dimensao_id):
    return jsonify(repositorio.obter_criterios_por_dimensao(dimensao_id))


@app.get("/api/dimensoes/<int:dimensao_id>/praticas")
def praticas(dimensao_id):
    return jsonify(repositorio.obter_praticas_por_dimensao(dimensao_id))


@app.get("/api/orgaos")
def orgaos():
    return jsonify(repositorio.obter_orgaos())


@app.get("/api/resultados")
def todos_resultados():
    """Lista as avaliações finalizadas. Use ?orgao=texto para filtrar."""
    orgao = request.args.get("orgao", "").strip()
    if orgao:
        return jsonify(repositorio.obter_resultados_por_orgao(orgao))
    return jsonify(repositorio.obter_todos_resultados())


@app.get("/api/resultados/<int:resultado_id>")
def resultado_por_id(resultado_id):
    resultado = repositorio.obter_resultado_por_id(resultado_id)
    if resultado is None:
        abort(404, "Resultado não encontrado")
    return jsonify(resultado)


# ---------------- Rotas do usuário (precisam de X-User-Id) ----------------

@app.post("/api/avaliacoes")
def salvar_avaliacao():
    """Corpo: {"pratica_id": 2, "nivel": 4, "evidencia": "texto opcional"}"""
    dados = request.get_json(force=True)
    nivel = dados.get("nivel")
    if not isinstance(nivel, int) or not 0 <= nivel <= 5:
        abort(400, "nivel deve ser um número inteiro de 0 a 5")
    repositorio.salvar_avaliacao(usuario_logado(), dados["pratica_id"], nivel, dados.get("evidencia"))
    return jsonify({"success": True})


@app.get("/api/avaliacoes")
def minhas_avaliacoes():
    return jsonify(repositorio.obter_avaliacoes_do_usuario(usuario_logado()))


@app.delete("/api/avaliacoes")
def limpar_avaliacoes():
    user_id = usuario_logado()
    repositorio.limpar_avaliacoes(user_id)
    repositorio.apagar_respondente_pendente(user_id)
    return jsonify({"success": True})


@app.get("/api/calcular-resultado")
def calcular_resultado():
    return jsonify(calcular_resultado_do_usuario(usuario_logado()))


@app.get("/api/meus-resultados")
def meus_resultados():
    return jsonify(repositorio.obter_resultados_do_usuario(usuario_logado()))


@app.get("/api/avaliacao-pendente")
def avaliacao_pendente():
    return jsonify(repositorio.obter_avaliacao_pendente(usuario_logado()))


@app.post("/api/respondente")
def salvar_respondente():
    """Corpo: {"name", "email", "cargo", "orgao", "processo_sei"}"""
    dados = request.get_json(force=True)
    erros = validar_respondente(dados)
    if erros:
        return jsonify({"success": False, "erros": erros}), 400
    repositorio.salvar_respondente_pendente(usuario_logado(), dados["name"], dados["email"],
                                            dados["cargo"], dados["orgao"], dados["processo_sei"])
    return jsonify({"success": True})


@app.post("/api/finalizar")
def finalizar():
    """Calcula, grava o resultado e devolve o id. Corpo: dados do respondente."""
    dados = request.get_json(force=True)
    erros = validar_respondente(dados)
    if erros:
        return jsonify({"success": False, "erros": erros}), 400
    novo_id = finalizar_avaliacao(usuario_logado(), dados)
    return jsonify({"success": True, "id": novo_id})


if __name__ == "__main__":
    # No seu computador: python api.py  (porta 5000)
    # No Google Cloud Run quem inicia é o gunicorn (veja o arquivo Procfile)
    import os
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
