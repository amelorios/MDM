"""
Matriz de KPAs do MDM: transforma as notas das práticas no nível de
maturidade do órgão (escada de 5 níveis, como no CMM e no IA-CM).

A matriz fica em dados/kpas.json. Cada KPA (Área-Chave de Processo)
pertence a um elemento (Liderança, Estratégia, Controle, Integridade,
Ambiental, Social), a um nível (2 a 5) e agrupa práticas do questionário
pelo código (ex.: "1.1.1"). Cada prática aparece em uma única KPA.

Como se calcula:

1. Situação de cada KPA, olhando as notas das suas práticas (sem as notas 0):
   - Institucionalizada: média >= 4,5 e menor nota >= 4
   - Atendida:           média >= 4,0 e menor nota >= 3
   - Parcial:            média >= 3,0 (mas sem chegar a "Atendida")
   - Não atendida:       média abaixo de 3,0
   Se todas as práticas da KPA forem 0, ela fica "Não se aplica" e não
   atrapalha a subida. Se nenhuma prática foi respondida, fica "Sem resposta"
   e conta como não atendida.

2. Nível de cada elemento: começa no 1 e sobe um degrau de cada vez (2, 3, 4)
   enquanto todas as KPAs do degrau estiverem atendidas. Para chegar ao 5,
   as KPAs dos níveis 2 a 4 precisam estar institucionalizadas e as do
   nível 5, atendidas.

3. Nível do órgão = o menor nível entre os elementos.
"""

from .calculo import media
from . import repositorio
from .modelo import e_versao_atual

SITUACOES = {
    "I": {"nome": "Institucionalizada", "cor": "#047857"},
    "A": {"nome": "Atendida", "cor": "#10b981"},
    "P": {"nome": "Parcial", "cor": "#f59e0b"},
    "N": {"nome": "Não atendida", "cor": "#ef4444"},
    "NA": {"nome": "Não se aplica", "cor": "#94a3b8"},
    "SR": {"nome": "Sem resposta", "cor": "#cbd5e1"},
}

CORES_NIVEL = {1: "#94a3b8", 2: "#bfdbfe", 3: "#60a5fa", 4: "#2563eb", 5: "#1e3a8a"}

# Situações que deixam o elemento subir de degrau
SOBE = ("I", "A", "NA")


def carregar_matriz(versao=None):
    """
    Lê a matriz (elementos, níveis e KPAs) de dados/kpas.json.
    Ela só vale para o modelo atual (CBMDF): para um resultado feito num modelo
    anterior, devolve None, porque os códigos das práticas são outros.
    """
    if not e_versao_atual(versao):
        return None
    return repositorio.ler_tabela("kpas")


def codigo_da_pratica(avaliacao):
    """
    Código da prática ("1.1.1"). Os resultados novos guardam o campo
    "pratica_codigo"; nos antigos, o código é o começo do nome.
    """
    codigo = avaliacao.get("pratica_codigo")
    if codigo:
        return codigo
    return (avaliacao.get("pratica_nome") or "").split(" ")[0]


def situacao_kpa(notas):
    """
    notas: notas das práticas da KPA que foram respondidas (0 a 5).
    Devolve (sigla da situação, média, menor nota).
    """
    if not notas:
        return "SR", None, None
    validas = [n for n in notas if n > 0]
    if not validas:
        return "NA", None, None
    m, menor = media(validas), min(validas)
    if m >= 4.5 and menor >= 4:
        return "I", m, menor
    if m >= 4.0 and menor >= 3:
        return "A", m, menor
    if m >= 3.0:
        return "P", m, menor
    return "N", m, menor


def nivel_do_elemento(situacoes_por_nivel):
    """
    situacoes_por_nivel: {2: ["A", "P"], 3: [...], ...}
    Aplica a regra da escada e devolve o nível (1 a 5).
    """
    nivel = 1
    for n in (2, 3, 4):
        if all(s in SOBE for s in situacoes_por_nivel.get(n, [])):
            nivel = n
        else:
            return nivel
    base_institucionalizada = all(s in ("I", "NA") for n in (2, 3, 4) for s in situacoes_por_nivel.get(n, []))
    topo_atendido = all(s in SOBE for s in situacoes_por_nivel.get(5, []))
    return 5 if base_institucionalizada and topo_atendido else 4


def calcular_matriz(avaliacoes_por_pratica, versao=None):
    """
    Recebe a lista "avaliacoes_por_pratica" de um resultado (e a versão do modelo
    em que ele foi feito) e devolve tudo o que as telas precisam: situação de cada
    KPA, nível de cada elemento, nível do órgão e as KPAs do próximo degrau.
    """
    matriz = carregar_matriz(versao)
    if not matriz:
        return None
    nota_por_codigo = {codigo_da_pratica(a): a["nivel"] for a in avaliacoes_por_pratica}
    nome_nivel = {n["nivel"]: n["nome"] for n in matriz["niveis"]}

    kpas = []
    for k in matriz["kpas"]:
        notas = [nota_por_codigo[c] for c in k["praticas"] if c in nota_por_codigo]
        sigla, m, menor = situacao_kpa(notas)
        kpas.append({**k, "situacao": sigla, "situacao_nome": SITUACOES[sigla]["nome"],
                     "cor": SITUACOES[sigla]["cor"], "media": m, "menor": menor,
                     "respondidas": len(notas)})

    elementos = []
    for e in matriz["elementos"]:
        do_elemento = [k for k in kpas if k["elemento"] == e["sigla"]]
        celulas = {n: [k for k in do_elemento if k["nivel"] == n] for n in (2, 3, 4, 5)}
        nivel = nivel_do_elemento({n: [k["situacao"] for k in lista] for n, lista in celulas.items()})
        elementos.append({**e, "nivel": nivel, "nivel_nome": nome_nivel[nivel], "celulas": celulas})

    nivel_global = min(e["nivel"] for e in elementos)
    return {
        "niveis": matriz["niveis"],
        "elementos": elementos,
        "kpas": kpas,
        "nivel": nivel_global,
        "nivel_nome": nome_nivel[nivel_global],
        "proximo_degrau": proximo_degrau(kpas, nivel_global),
        "contagem": {s: sum(1 for k in kpas if k["situacao"] == s) for s in SITUACOES},
    }


def proximo_degrau(kpas, nivel_global):
    """KPAs que faltam para o órgão subir um nível (é por onde começar o Plano de Ação)."""
    if nivel_global >= 5:
        return []
    if nivel_global < 4:
        alvo = nivel_global + 1
        return [k for k in kpas if k["nivel"] == alvo and k["situacao"] not in SOBE]
    # Do 4 para o 5: institucionalizar a base e atender as KPAs do nível 5
    return [k for k in kpas
            if (k["nivel"] < 5 and k["situacao"] not in ("I", "NA"))
            or (k["nivel"] == 5 and k["situacao"] not in SOBE)]
