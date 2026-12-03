"""
Identificação do usuário.

O sistema original usa o login OAuth da plataforma Manus. Aqui, cada
navegador recebe um número de usuário guardado num cookie assinado
(a "sessão" do Flask). Assim, cada pessoa continua a avaliação de onde
parou, no mesmo navegador, sem precisar de senha.
"""

import secrets

from flask import session


def usuario_atual():
    """Devolve o número do usuário deste navegador (cria um na primeira visita)."""
    if "user_id" not in session:
        session["user_id"] = secrets.randbelow(2**53)  # número aleatório grande
        session.permanent = True  # o cookie dura 31 dias
    return session["user_id"]
