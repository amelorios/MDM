"""
Validação dos dados do respondente (equivale a validateForm em
client/src/pages/RespondentInfo.tsx).
"""

import re

PADRAO_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
# Formato do processo SEI: XXXXX-XXXXXXXX/XXXX-XX (ex.: 00480-00001743/2026-71)
PADRAO_SEI = re.compile(r"^\d{5}-\d{8}/\d{4}-\d{2}$")


def formatar_sei(texto):
    """Aplica a máscara do SEI a partir dos dígitos digitados."""
    digitos = re.sub(r"\D", "", texto)[:19]
    partes = [digitos[0:5], digitos[5:13], digitos[13:17], digitos[17:19]]
    resultado = partes[0]
    if partes[1]:
        resultado += "-" + partes[1]
    if partes[2]:
        resultado += "/" + partes[2]
    if partes[3]:
        resultado += "-" + partes[3]
    return resultado


def validar_respondente(dados):
    """
    Recebe um dicionário com name, email, cargo, orgao e processo_sei.
    Devolve um dicionário de erros (vazio quando está tudo certo).
    """
    erros = {}
    if not dados.get("name", "").strip():
        erros["name"] = "Nome é obrigatório"

    email = dados.get("email", "").strip()
    if not email:
        erros["email"] = "Email é obrigatório"
    elif not PADRAO_EMAIL.match(email):
        erros["email"] = "Email inválido"

    if not dados.get("cargo", "").strip():
        erros["cargo"] = "Cargo é obrigatório"
    if not dados.get("orgao", "").strip():
        erros["orgao"] = "Órgão é obrigatório"

    sei = dados.get("processo_sei", "").strip()
    if not sei:
        erros["processo_sei"] = "Número do processo SEI é obrigatório"
    elif not PADRAO_SEI.match(sei):
        erros["processo_sei"] = "Use o formato 00000-00000000/0000-00"
    return erros
