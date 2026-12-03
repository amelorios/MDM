"""
Identificação do usuário.

Há dois modos:

1. Login com conta Google (produção, no Google Cloud Run)
   Ligado quando existe a variável de ambiente IAP_AUDIENCE.
   O IAP (Identity-Aware Proxy) do Google mostra a tela de login e só
   deixa passar as contas autorizadas. A cada pedido, ele envia um
   "crachá" assinado (um JWT, no cabeçalho X-Goog-IAP-JWT-Assertion) com o
   e-mail da pessoa. Aqui conferimos a assinatura desse crachá e usamos o
   e-mail como identificação. Assim cada pessoa vê as próprias avaliações
   em qualquer computador.

   Variáveis de ambiente:
     IAP_AUDIENCE         /projects/NUMERO_DO_PROJETO/locations/REGIAO/services/mdm-api
     DOMINIOS_PERMITIDOS  opcional. Ex.: "df.gov.br" aceita fulano@df.gov.br e
                          fulano@economia.df.gov.br. Separe vários por vírgula.

2. Sem login (no seu computador, para testes)
   Cada navegador recebe um número guardado num cookie.
"""

import os
import secrets

import jwt  # biblioteca PyJWT
from flask import g, session

URL_CHAVES_IAP = "https://www.gstatic.com/iap/verify/public_key-jwk"
EMISSOR_IAP = "https://cloud.google.com/iap"
CABECALHO_IAP = "X-Goog-IAP-JWT-Assertion"

_cliente_chaves = None


class AcessoNegado(Exception):
    """O crachá do IAP está faltando, é inválido ou o e-mail não é permitido."""


def login_google_ativo():
    return bool(os.environ.get("IAP_AUDIENCE"))


def link_sair():
    """Endereço que apaga o login do IAP neste navegador."""
    return "/?gcp-iap-mode=CLEAR_LOGIN_COOKIE"


def _chave_publica(token):
    """Busca no Google a chave pública que assinou o crachá (fica em cache por 1 hora)."""
    global _cliente_chaves
    if _cliente_chaves is None:
        _cliente_chaves = jwt.PyJWKClient(URL_CHAVES_IAP, cache_keys=True, lifespan=3600, timeout=10)
    return _cliente_chaves.get_signing_key_from_jwt(token).key


def _dominio_permitido(email):
    dominios = [d.strip().lower() for d in os.environ.get("DOMINIOS_PERMITIDOS", "").split(",") if d.strip()]
    if not dominios:
        return True  # sem filtro: vale quem o IAP deixou passar
    dominio_do_email = email.rsplit("@", 1)[-1]
    return any(dominio_do_email == d or dominio_do_email.endswith("." + d) for d in dominios)


def verificar_cracha(token):
    """
    Confere o crachá (JWT) do IAP e devolve o e-mail da pessoa.
    Regras do Google: algoritmo ES256, emissor https://cloud.google.com/iap,
    público (aud) igual ao IAP_AUDIENCE, e dentro do prazo de validade.
    """
    if not token:
        raise AcessoNegado("Crachá do IAP ausente")
    try:
        dados = jwt.decode(
            token,
            _chave_publica(token),
            algorithms=["ES256"],
            audience=os.environ["IAP_AUDIENCE"],
            issuer=EMISSOR_IAP,
            leeway=30,  # tolerância de 30 segundos no relógio, como diz o Google
            options={"require": ["exp", "iat", "aud", "iss", "email"]},
        )
    except Exception as erro:  # assinatura, prazo, público ou emissor errados
        raise AcessoNegado(f"Crachá do IAP inválido: {erro}") from erro

    email = dados["email"].strip().lower()
    if not _dominio_permitido(email):
        raise AcessoNegado(f"O e-mail {email} não pertence a um domínio permitido")
    return email


def email_logado():
    """E-mail de quem entrou com a conta Google (ou None, sem login)."""
    return g.get("email")


def usuario_atual():
    """
    Identificação do usuário usada para guardar as avaliações:
    o e-mail (com login Google) ou um número do cookie (sem login).
    """
    if login_google_ativo():
        if not g.get("email"):
            raise AcessoNegado("Usuário não identificado")
        return g.email
    if "user_id" not in session:
        session["user_id"] = secrets.randbelow(2**53)  # número aleatório grande
        session.permanent = True  # o cookie dura 31 dias
    return session["user_id"]
