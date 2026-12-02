"""
Lógica de cálculo de maturidade MDM (equivale a shared/mdm.ts).

Hierarquia:
1. Prática: nota de 0 a 5 (dada pelo usuário; 0 = "Não se aplica")
2. Critério: média das notas das práticas (sem contar as notas 0)
3. Dimensão: média das notas dos critérios
4. Nota final MDM: média das notas das dimensões

Diagnóstico pela nota:
- Otimizado:  nota >= 4.0
- Sustentado: 3.0 <= nota < 4.0
- Básico:     2.0 <= nota < 3.0
- Limitado:   nota < 2.0

REGRA IMPORTANTE: o nível 0 ("Não se aplica") NÃO entra na média.
Se todas as práticas de um critério forem 0, o critério fica com nota 0.
"""

NIVEIS_MATURIDADE = [
    {"nivel": 0, "descricao": "Não se aplica"},
    {"nivel": 1, "descricao": "Não iniciada"},
    {"nivel": 2, "descricao": "Em planejamento"},
    {"nivel": 3, "descricao": "Iniciada"},
    {"nivel": 4, "descricao": "Em execução"},
    {"nivel": 5, "descricao": "Institucionalizada"},
]

CORES_DIAGNOSTICO = {
    "Otimizado": "#10b981",   # verde
    "Sustentado": "#3b82f6",  # azul
    "Básico": "#f59e0b",      # amarelo
    "Limitado": "#ef4444",    # vermelho
}


def media(numeros):
    """Média simples. Lista vazia devolve 0."""
    if len(numeros) == 0:
        return 0
    return sum(numeros) / len(numeros)


def calcular_nota_criterio(notas_praticas):
    """Média das práticas, ignorando as notas 0 ("Não se aplica")."""
    notas_validas = [nota for nota in notas_praticas if nota > 0]
    return media(notas_validas)


def calcular_nota_dimensao(notas_criterios):
    """Média das notas dos critérios."""
    return media(notas_criterios)


def calcular_nota_final(notas_dimensoes):
    """Média das notas das dimensões."""
    return media(notas_dimensoes)


def obter_diagnostico(nota):
    """Transforma uma nota (0 a 5) no nome do diagnóstico."""
    if nota >= 4.0:
        return "Otimizado"
    if nota >= 3.0:
        return "Sustentado"
    if nota >= 2.0:
        return "Básico"
    return "Limitado"


def obter_cor_diagnostico(diagnostico):
    """Cor usada nos gráficos para cada diagnóstico (cinza se não existir)."""
    return CORES_DIAGNOSTICO.get(diagnostico, "#6b7280")
