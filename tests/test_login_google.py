"""
Testes do login com conta Google (IAP).

Como não dá para usar o Google de verdade nos testes, criamos uma chave
própria que faz o papel da chave do IAP e "fabricamos" crachás (JWT):
válidos, vencidos, com assinatura falsa, para outro sistema etc.
"""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from mdm import repositorio, usuario

AUDIENCE = "/projects/123456/locations/southamerica-east1/services/mdm-api"
CHAVE_IAP = ec.generate_private_key(ec.SECP256R1())     # faz o papel da chave do Google
CHAVE_FALSA = ec.generate_private_key(ec.SECP256R1())   # chave de um impostor


def cracha(email="ana@economia.df.gov.br", chave=CHAVE_IAP, **mudancas):
    """Fabrica um crachá do IAP."""
    agora = int(time.time())
    dados = {"iss": "https://cloud.google.com/iap", "aud": AUDIENCE, "iat": agora,
             "exp": agora + 600, "email": email, "sub": "accounts.google.com:1"}
    dados.update(mudancas)
    return jwt.encode(dados, chave, algorithm="ES256", headers={"kid": "teste"})


@pytest.fixture
def sistema(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste")
    monkeypatch.setenv("IAP_AUDIENCE", AUDIENCE)
    monkeypatch.delenv("DOMINIOS_PERMITIDOS", raising=False)
    monkeypatch.setattr(repositorio, "PASTA_DADOS", tmp_path)
    # Em vez de buscar a chave no Google, usa a nossa chave de teste
    monkeypatch.setattr(usuario, "_chave_publica", lambda token: CHAVE_IAP.public_key())
    from api import app
    return app.test_client()


def entrar(email="ana@economia.df.gov.br", **mudancas):
    return {"X-Goog-IAP-JWT-Assertion": cracha(email, **mudancas)}


def test_sem_cracha_nao_entra(sistema):
    resposta = sistema.get("/")
    assert resposta.status_code == 403
    assert "Acesso não autorizado" in resposta.get_data(as_text=True)
    assert sistema.get("/api/dimensoes").status_code == 403
    assert sistema.get("/static/estilo.css").status_code == 200  # só o visual é liberado


def test_cracha_valido_entra_e_mostra_o_email(sistema):
    resposta = sistema.get("/", headers=entrar())
    html = resposta.get_data(as_text=True)
    assert resposta.status_code == 200
    assert "ana@economia.df.gov.br" in html
    assert "gcp-iap-mode=CLEAR_LOGIN_COOKIE" in html  # botão Sair


@pytest.mark.parametrize("cabecalho", [
    {"X-Goog-IAP-JWT-Assertion": cracha(chave=CHAVE_FALSA)},           # assinatura falsa
    {"X-Goog-IAP-JWT-Assertion": cracha(exp=int(time.time()) - 120)},  # vencido
    {"X-Goog-IAP-JWT-Assertion": cracha(aud="/projects/999/outro")},  # feito para outro sistema
    {"X-Goog-IAP-JWT-Assertion": cracha(iss="https://impostor.com")},  # emissor errado
    {"X-Goog-IAP-JWT-Assertion": "isto-nao-e-um-jwt"},
    {"X-Goog-Authenticated-User-Email": "accounts.google.com:ana@df.gov.br"},  # cabeçalho sem assinatura
])
def test_crachas_invalidos_sao_recusados(sistema, cabecalho):
    assert sistema.get("/", headers=cabecalho).status_code == 403


def test_x_user_id_nao_funciona_com_login(sistema):
    """Com login Google, ninguém consegue se passar por outra pessoa pelo X-User-Id."""
    sistema.post("/api/avaliacoes", json={"pratica_id": 1, "nivel": 5},
                 headers={**entrar("ana@df.gov.br"), "X-User-Id": "42"})
    avaliacoes = repositorio.ler_tabela("avaliacoes")
    assert avaliacoes[0]["user_id"] == "ana@df.gov.br"


def test_cada_conta_ve_so_a_sua_avaliacao(sistema):
    sistema.post("/api/avaliacoes", json={"pratica_id": 1, "nivel": 5}, headers=entrar("ana@df.gov.br"))
    assert "Avaliação em andamento" in sistema.get("/", headers=entrar("ana@df.gov.br")).get_data(as_text=True)
    assert "Avaliação em andamento" not in sistema.get("/", headers=entrar("bruno@df.gov.br")).get_data(as_text=True)


def test_email_do_login_ja_vem_no_formulario(sistema):
    html = sistema.get("/respondente", headers=entrar("Ana@Economia.DF.gov.br")).get_data(as_text=True)
    assert 'value="ana@economia.df.gov.br"' in html


def test_filtro_por_dominio(sistema, monkeypatch):
    monkeypatch.setenv("DOMINIOS_PERMITIDOS", "df.gov.br")
    assert sistema.get("/", headers=entrar("ana@df.gov.br")).status_code == 200
    assert sistema.get("/", headers=entrar("ana@economia.df.gov.br")).status_code == 200  # subdomínio
    assert sistema.get("/", headers=entrar("ana@gmail.com")).status_code == 403
    assert sistema.get("/", headers=entrar("ana@falsodf.gov.br")).status_code == 403


def test_avaliacao_completa_com_login(sistema):
    h = entrar("ana@economia.df.gov.br")
    sistema.post("/respondente", headers=h, data={
        "name": "Ana", "email": "ana@economia.df.gov.br", "cargo": "Analista",
        "orgao": "CASA CIVIL DO DISTRITO FEDERAL", "processo_sei": "00480-00001743/2026-71"})
    for pratica in repositorio.ler_tabela("praticas"):
        sistema.post("/api/avaliacoes", json={"pratica_id": pratica["id"], "nivel": 3}, headers=h)
    destino = sistema.post("/finalizar", headers=h).headers["Location"]
    assert "Sustentado" in sistema.get(destino, headers=h).get_data(as_text=True)
    assert "Dashboard de evolução" in sistema.get("/dashboard", headers=h).get_data(as_text=True)
