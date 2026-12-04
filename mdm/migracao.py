"""
Cuida das avaliações em andamento quando o modelo MDM muda.

As notas em andamento (avaliacoes.json) apontam para as práticas pelo número
(pratica_id). Quando a lista de práticas muda, o número 5, por exemplo, passa
a ser outra prática, e a nota ficaria na prática errada. Por isso, na primeira
vez que o sistema inicia com um modelo novo, esta função:

  1. guarda uma cópia de segurança: avaliacoes_backup_<versão antiga>.json;
  2. apaga as notas em andamento (quem estava respondendo começa de novo,
     com os dados do respondente já preenchidos);
  3. grava em .modelo_versao a versão atual, para não repetir.

Os resultados já finalizados não mudam.
"""

import logging

from . import repositorio
from .modelo import VERSAO_INICIAL, versao_atual

ARQUIVO_MARCADOR = ".modelo_versao"
log = logging.getLogger(__name__)


def versao_dos_dados():
    """Versão do modelo das avaliações gravadas (ou a inicial, se nunca foi marcada)."""
    marcador = repositorio.PASTA_DADOS / ARQUIVO_MARCADOR
    if marcador.exists():
        return marcador.read_text(encoding="utf-8").strip()
    return VERSAO_INICIAL


def _marcar(versao):
    repositorio.PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    (repositorio.PASTA_DADOS / ARQUIVO_MARCADOR).write_text(versao + "\n", encoding="utf-8")


def migrar_avaliacoes():
    """Faz o ajuste, se for preciso. Devolve um resumo (ou None se não havia nada a fazer)."""
    atual, anterior = versao_atual(), versao_dos_dados()
    if atual == anterior:
        return None

    avaliacoes = repositorio.ler_tabela("avaliacoes")
    if avaliacoes:
        repositorio.gravar_tabela(f"avaliacoes_backup_{anterior}", avaliacoes)
        repositorio.gravar_tabela("avaliacoes", [])
    _marcar(atual)

    if not avaliacoes:
        return None
    resumo = {"de": anterior, "para": atual, "descartadas": len(avaliacoes),
              "usuarios": len({a["user_id"] for a in avaliacoes})}
    log.warning("Modelo MDM mudou de %(de)s para %(para)s: %(descartadas)d notas em andamento de "
                "%(usuarios)d usuário(s) foram descartadas (cópia em avaliacoes_backup_%(de)s.json)", resumo)
    return resumo
