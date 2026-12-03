"""
Acesso aos dados (equivale a server/db.ts).

No sistema original os dados ficam num banco MySQL. Aqui cada tabela é
um arquivo .json dentro da pasta "dados/":

  Tabelas fixas (o conteúdo do questionário):
    dimensoes.json, criterios.json, praticas.json, orgaos.json, kpas.json

  Tabelas que o sistema preenche (criadas na primeira gravação):
    avaliacoes.json               -> nota de cada prática, por usuário
    resultados.json               -> avaliações finalizadas
    respondentes_pendentes.json   -> dados de quem ainda não finalizou
"""

import json
import os
from datetime import datetime
from pathlib import Path

# Pasta "dados/" que vem junto com o código (tabelas fixas do questionário)
PASTA_DADOS_PADRAO = Path(__file__).resolve().parent.parent / "dados"

# Onde gravar. Normalmente é a mesma pasta "dados/". No Google Cloud Run,
# a variável de ambiente MDM_PASTA_DADOS aponta para um bucket do Cloud
# Storage montado como pasta, para as respostas não se perderem.
PASTA_DADOS = Path(os.environ.get("MDM_PASTA_DADOS") or PASTA_DADOS_PADRAO)


# ---------------------------------------------------------------------
# Funções auxiliares para ler e gravar os arquivos JSON
# ---------------------------------------------------------------------

TABELAS_FIXAS = {"dimensoes", "criterios", "praticas", "orgaos", "niveis_maturidade", "diagnosticos", "kpas"}


def ler_tabela(nome):
    """
    Lê <PASTA_DADOS>/<nome>.json. As tabelas fixas, se não estiverem lá,
    são lidas da pasta "dados/" do código. Arquivo inexistente = lista vazia.
    """
    pastas = [PASTA_DADOS]
    if nome in TABELAS_FIXAS:
        pastas.append(PASTA_DADOS_PADRAO)
    for pasta in pastas:
        caminho = pasta / f"{nome}.json"
        if caminho.exists():
            with open(caminho, encoding="utf-8") as arquivo:
                return json.load(arquivo)
    return []


def gravar_tabela(nome, linhas):
    """Grava a lista de registros em dados/<nome>.json."""
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    caminho = PASTA_DADOS / f"{nome}.json"
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(linhas, arquivo, ensure_ascii=False, indent=2)


def proximo_id(linhas):
    """Simula o AUTO_INCREMENT do banco: maior id + 1."""
    if not linhas:
        return 1
    return max(linha["id"] for linha in linhas) + 1


def agora():
    """Data e hora atual em texto (formato ISO), para guardar no JSON."""
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------------
# Estrutura do questionário
# ---------------------------------------------------------------------

def obter_dimensoes():
    return sorted(ler_tabela("dimensoes"), key=lambda d: d["ordem"])


def obter_criterios_por_dimensao(dimensao_id):
    criterios = [c for c in ler_tabela("criterios") if c["dimensao_id"] == dimensao_id]
    return sorted(criterios, key=lambda c: c["ordem"])


def obter_praticas_por_criterio(criterio_id):
    praticas = [p for p in ler_tabela("praticas") if p["criterio_id"] == criterio_id]
    return sorted(praticas, key=lambda p: p["ordem"])


def obter_praticas_por_dimensao(dimensao_id):
    praticas = [p for p in ler_tabela("praticas") if p["dimensao_id"] == dimensao_id]
    return sorted(praticas, key=lambda p: p["ordem"])


def obter_orgaos():
    return sorted(ler_tabela("orgaos"), key=lambda o: o["codigo"])


# ---------------------------------------------------------------------
# Avaliações (nota de cada prática)
# ---------------------------------------------------------------------

def obter_avaliacoes_do_usuario(user_id):
    return [a for a in ler_tabela("avaliacoes") if a["user_id"] == user_id]


def salvar_avaliacao(user_id, pratica_id, nivel, evidencia=None):
    """Grava a nota de uma prática. Se já existir, atualiza."""
    if nivel not in range(0, 6):
        raise ValueError("O nível precisa estar entre 0 e 5")

    avaliacoes = ler_tabela("avaliacoes")
    existente = None
    for avaliacao in avaliacoes:
        if avaliacao["user_id"] == user_id and avaliacao["pratica_id"] == pratica_id:
            existente = avaliacao
            break

    if existente:
        existente["nivel"] = nivel
        existente["evidencia"] = evidencia or None
        existente["updated_at"] = agora()
    else:
        avaliacoes.append({
            "id": proximo_id(avaliacoes),
            "user_id": user_id,
            "pratica_id": pratica_id,
            "nivel": nivel,
            "evidencia": evidencia or None,
            "observacoes": None,
            "created_at": agora(),
            "updated_at": agora(),
        })
    gravar_tabela("avaliacoes", avaliacoes)


def limpar_avaliacoes(user_id):
    """Apaga as notas do usuário para começar uma avaliação nova."""
    avaliacoes = [a for a in ler_tabela("avaliacoes") if a["user_id"] != user_id]
    gravar_tabela("avaliacoes", avaliacoes)


# ---------------------------------------------------------------------
# Resultados (avaliações finalizadas)
# ---------------------------------------------------------------------

def salvar_resultado(resultado):
    """Grava um resultado finalizado e devolve o id criado."""
    resultados = ler_tabela("resultados")
    novo = dict(resultado)
    novo["id"] = proximo_id(resultados)
    novo["created_at"] = agora()
    novo["updated_at"] = agora()
    resultados.append(novo)
    gravar_tabela("resultados", resultados)
    return novo["id"]


def _mais_recentes_primeiro(resultados):
    return sorted(resultados, key=lambda r: (r["created_at"], r["id"]), reverse=True)


def obter_resultados_do_usuario(user_id):
    return _mais_recentes_primeiro([r for r in ler_tabela("resultados") if r["user_id"] == user_id])


def obter_resultados_por_orgao(texto):
    """Busca parcial pelo órgão (como o LIKE '%texto%' do SQL), sem diferenciar maiúsculas."""
    texto = texto.lower()
    return _mais_recentes_primeiro(
        [r for r in ler_tabela("resultados") if texto in (r.get("orgao") or "").lower()]
    )


def obter_todos_resultados():
    return _mais_recentes_primeiro(ler_tabela("resultados"))


def obter_resultado_por_id(resultado_id):
    for resultado in ler_tabela("resultados"):
        if resultado["id"] == resultado_id:
            return resultado
    return None


# ---------------------------------------------------------------------
# Respondente de avaliação em andamento
# ---------------------------------------------------------------------

def salvar_respondente_pendente(user_id, nome, email, cargo, orgao, processo_sei=None):
    pendentes = ler_tabela("respondentes_pendentes")
    dados = {
        "user_id": user_id,
        "name": nome,
        "email": email,
        "cargo": cargo,
        "orgao": orgao,
        "processo_sei": processo_sei or None,
        "updated_at": agora(),
    }
    for pendente in pendentes:
        if pendente["user_id"] == user_id:
            pendente.update(dados)
            break
    else:  # o "else" do for roda quando o laço termina sem "break"
        dados["id"] = proximo_id(pendentes)
        dados["created_at"] = agora()
        pendentes.append(dados)
    gravar_tabela("respondentes_pendentes", pendentes)


def obter_respondente_pendente(user_id):
    """Dados do respondente da avaliação em andamento (ou None)."""
    for pendente in ler_tabela("respondentes_pendentes"):
        if pendente["user_id"] == user_id:
            return pendente
    return None


def apagar_respondente_pendente(user_id):
    pendentes = [p for p in ler_tabela("respondentes_pendentes") if p["user_id"] != user_id]
    gravar_tabela("respondentes_pendentes", pendentes)


def obter_avaliacao_pendente(user_id):
    """
    Diz se o usuário tem uma avaliação começada e não finalizada.
    Devolve None se não houver nada pendente.
    """
    total_praticas = len(ler_tabela("praticas"))
    avaliacoes = obter_avaliacoes_do_usuario(user_id)
    if not avaliacoes:
        return None

    ultima_alteracao = max(a["updated_at"] for a in avaliacoes)

    # Se já existe um resultado gravado depois da última nota, está finalizada
    resultados = obter_resultados_do_usuario(user_id)
    if resultados and resultados[0]["created_at"] >= ultima_alteracao:
        return None

    respondente = None
    for pendente in ler_tabela("respondentes_pendentes"):
        if pendente["user_id"] == user_id:
            respondente = {chave: pendente[chave]
                           for chave in ("name", "email", "cargo", "orgao", "processo_sei")}

    return {
        "respondidas": len(avaliacoes),
        "total_praticas": total_praticas,
        "percentual": round(len(avaliacoes) / total_praticas * 100) if total_praticas else 0,
        "ultima_alteracao": ultima_alteracao,
        "respondente": respondente,
    }
