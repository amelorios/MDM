"""
Gráficos em SVG (desenho vetorial que o navegador mostra direto).

No sistema original os gráficos usavam a biblioteca "recharts" (React).
Aqui eles são montados em Python, como texto SVG, sem depender de nada.
"""

from markupsafe import Markup, escape

LARGURA = 640
ALTURA = 280
MARGEM_ESQ, MARGEM_DIR, MARGEM_TOPO, MARGEM_BAIXO = 40, 16, 16, 44


def _br(nota):
    """Nota com 2 casas e vírgula: 3.5 -> "3,50"."""
    return f"{nota:.2f}".replace(".", ",")


def _y(nota):
    """Converte uma nota (0 a 5) na posição vertical do gráfico."""
    altura_util = ALTURA - MARGEM_TOPO - MARGEM_BAIXO
    return MARGEM_TOPO + altura_util * (1 - nota / 5)


def _grade():
    """Linhas horizontais de 0 a 5 com os números à esquerda."""
    partes = []
    for nota in range(6):
        y = _y(nota)
        partes.append(
            f'<line x1="{MARGEM_ESQ}" y1="{y:.1f}" x2="{LARGURA - MARGEM_DIR}" y2="{y:.1f}" '
            f'stroke="#e2e8f0" stroke-dasharray="3 3"/>'
            f'<text x="{MARGEM_ESQ - 8}" y="{y + 4:.1f}" text-anchor="end" class="eixo">{nota}</text>'
        )
    return "".join(partes)


def grafico_barras(itens, cor="#3b82f6"):
    """
    itens: lista de (rótulo, nota). Desenha uma barra por item.
    """
    if not itens:
        return Markup("")
    largura_util = LARGURA - MARGEM_ESQ - MARGEM_DIR
    espaco = largura_util / len(itens)
    largura_barra = min(120, espaco * 0.6)
    partes = [_grade()]
    for i, (rotulo, nota) in enumerate(itens):
        centro = MARGEM_ESQ + espaco * (i + 0.5)
        y = _y(nota)
        altura = _y(0) - y
        partes.append(
            f'<rect x="{centro - largura_barra / 2:.1f}" y="{y:.1f}" width="{largura_barra:.1f}" '
            f'height="{altura:.1f}" rx="4" fill="{cor}"><title>{escape(rotulo)}: {_br(nota)}</title></rect>'
            f'<text x="{centro:.1f}" y="{y - 6:.1f}" text-anchor="middle" class="valor">{_br(nota)}</text>'
            f'<text x="{centro:.1f}" y="{ALTURA - MARGEM_BAIXO + 18}" text-anchor="middle" class="eixo">'
            f"{escape(rotulo)}</text>"
        )
    return Markup(
        f'<svg viewBox="0 0 {LARGURA} {ALTURA}" class="grafico" role="img">{"".join(partes)}</svg>'
    )


def grafico_linha(pontos, cor="#3b82f6"):
    """
    pontos: lista de (rótulo do eixo X, nota). Desenha uma linha ligando as notas.
    """
    if not pontos:
        return Markup("")
    largura_util = LARGURA - MARGEM_ESQ - MARGEM_DIR
    if len(pontos) == 1:
        xs = [MARGEM_ESQ + largura_util / 2]
    else:
        passo = largura_util / (len(pontos) - 1)
        xs = [MARGEM_ESQ + passo * i for i in range(len(pontos))]
    # Com muitos pontos, mostra só alguns rótulos para não encavalar
    pular = max(1, len(pontos) // 8)

    partes = [_grade()]
    caminho = " ".join(f"{x:.1f},{_y(nota):.1f}" for x, (_, nota) in zip(xs, pontos))
    partes.append(f'<polyline points="{caminho}" fill="none" stroke="{cor}" stroke-width="2.5"/>')
    for i, (x, (rotulo, nota)) in enumerate(zip(xs, pontos)):
        partes.append(
            f'<circle cx="{x:.1f}" cy="{_y(nota):.1f}" r="4.5" fill="{cor}">'
            f"<title>{escape(rotulo)}: {_br(nota)}</title></circle>"
        )
        if i % pular == 0 or i == len(pontos) - 1:
            partes.append(
                f'<text x="{x:.1f}" y="{ALTURA - MARGEM_BAIXO + 18}" text-anchor="middle" class="eixo">'
                f"{escape(rotulo)}</text>"
            )
    return Markup(
        f'<svg viewBox="0 0 {LARGURA} {ALTURA}" class="grafico" role="img">{"".join(partes)}</svg>'
    )
