"""
API web do MDM (equivale a server/routers.ts).

Como usar:
    pip install flask
    python api.py
Depois abra http://localhost:5000/api/dimensoes no navegador.

O sistema original usa login OAuth (Manus). Aqui, para simplificar, as
rotas "protegidas" pegam o usuário do cabeçalho HTTP "X-User-Id".
Antes de colocar em produção, troque isso por um login de verdade.
"""

from flask import Flask, abort, jsonify, request

from mdm import repositorio
from mdm.respondente import validar_respondente
from mdm.resultado import calcular_resultado_do_usuario, finalizar_avaliacao

app = Flask(__name__)
app.json.ensure_ascii = False  # mostra acentos normalmente


def usuario_logado():
    """Lê o id do usuário do cabeçalho X-User-Id (401 se faltar)."""
    valor = request.headers.get("X-User-Id", "")
    if not valor.isdigit():
        abort(401, "Informe o cabeçalho X-User-Id")
    return int(valor)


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
