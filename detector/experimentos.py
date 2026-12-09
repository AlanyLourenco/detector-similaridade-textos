"""Experimentos de desempenho (seção 13 e teste T09).

Procedimento:
  * entradas sintéticas com conteúdo controlado: o texto 1 sorteia `tamanho` palavras de um
    vocabulário fixo (semente fixa, portanto reproduzível); o texto 2 é uma cópia em que cerca de
    20% das posições sofrem substituição, remoção ou inserção;
  * a normalização/tokenização é medida separadamente; os métodos recebem listas de tokens prontas,
    para que só o núcleo de cada algoritmo seja cronometrado;
  * cada medição é repetida e a mediana é registrada (time.perf_counter, coleta de lixo desligada);
  * o pico de memória é medido numa execução separada com tracemalloc (que deixa o código mais
    lento e por isso não é usado durante a cronometragem).
"""
from __future__ import annotations

import csv
import json
import math
import random
import tracemalloc
from dataclasses import asdict, dataclass
from pathlib import Path

from . import metodos as M
from .medicao import ambiente, medir
from .preprocessamento import tokenizar

VOCABULARIO = """algoritmo estrutura dados ordenacao busca grafo arvore vetor matriz lista pilha fila
heap tabela hash chave valor custo tempo espaco memoria complexidade analise projeto recursao iteracao
laco condicao entrada saida problema solucao instancia tamanho limite superior inferior assintotico
notacao funcao crescimento logaritmo linear quadratico cubico exponencial polinomial programa dinamica
guloso divisao conquista particao pivo intercalacao insercao selecao bolha contagem radix balde
caminho minimo maximo fluxo corte rede vertice aresta peso grau ciclo componente conexa profundidade
largura topologica arvore geradora prim kruskal dijkstra bellman floyd warshall subsequencia comum
distancia edicao texto palavra token frequencia conjunto uniao intersecao cosseno similaridade
documento corpus normalizacao acento pontuacao relatorio teste correcao desempenho experimento grafico
medida mediana media desvio padrao repeticao semente aleatorio controle variavel parametro resultado
""".split()

METODOS_EXPERIMENTO = {
    "jaccard": ("Jaccard", M.similaridade_jaccard),
    "cosseno": ("Cosseno", M.similaridade_cosseno),
    "ngramas": ("n-gramas (n=3)", lambda a, b: M.ngramas_comuns(a, b, 3)),
    "lcs": ("LCS matricial", M.comprimento_lcs),
    "lcs_linear": ("LCS duas linhas", M.comprimento_lcs_linear),
    "levenshtein": ("Levenshtein matricial", M.distancia_levenshtein),
    "levenshtein_linear": ("Levenshtein duas linhas", M.distancia_levenshtein_linear),
}
QUADRATICOS = {"lcs", "lcs_linear", "levenshtein", "levenshtein_linear"}
TAMANHOS_PADRAO = (100, 500, 1000, 2000, 5000)


@dataclass
class Linha:
    tamanho: int
    tokens1: int
    tokens2: int
    metodo: str
    nome: str
    repeticoes: int
    mediana_s: float
    media_s: float
    minimo_s: float
    maximo_s: float
    desvio_s: float
    pico_memoria_bytes: int | None


def gerar_textos(tamanho: int, semente: int = 2026, taxa_alteracao: float = 0.2) -> tuple[str, str]:
    """Par de textos controlados com `tamanho` palavras (o segundo fica com ≈ tamanho palavras)."""
    rnd = random.Random(semente * 100_003 + tamanho)
    t1 = rnd.choices(VOCABULARIO, k=tamanho)
    t2 = []
    for palavra in t1:
        sorteio = rnd.random()
        if sorteio < taxa_alteracao / 3:             # substituição
            t2.append(rnd.choice(VOCABULARIO))
        elif sorteio < 2 * taxa_alteracao / 3:       # remoção
            continue
        elif sorteio < taxa_alteracao:               # inserção antes da palavra
            t2.extend([rnd.choice(VOCABULARIO), palavra])
        else:
            t2.append(palavra)
    return " ".join(t1), " ".join(t2)


def _pico_memoria(funcao, a, b) -> int:
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        funcao(a, b)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def executar(tamanhos=TAMANHOS_PADRAO, repeticoes: int = 5, repeticoes_grandes: int = 3,
             limite_grande: int = 2000, memoria_ate: int = 2000, metodos=tuple(METODOS_EXPERIMENTO),
             semente: int = 2026, progresso=None) -> list[Linha]:
    """Executa o experimento. Para tamanhos > limite_grande, os métodos O(nm) usam repeticoes_grandes."""
    linhas = []
    for tam in tamanhos:
        t1, t2 = gerar_textos(tam, semente)
        (a, b), med = medir(lambda x, y: (tokenizar(x), tokenizar(y)), t1, t2, repeticoes=repeticoes)
        linhas.append(Linha(tam, len(a), len(b), "preprocessamento", "Normalização + tokenização",
                            med.repeticoes, med.mediana, med.media, med.minimo, med.maximo, med.desvio, None))
        for chave in metodos:
            nome, f = METODOS_EXPERIMENTO[chave]
            rep = repeticoes_grandes if (chave in QUADRATICOS and tam > limite_grande) else repeticoes
            if progresso:
                progresso(f"n = {tam:>5}  {nome:<24} ({rep} repetições)")
            _, med = medir(f, a, b, repeticoes=rep)
            pico = _pico_memoria(f, a, b) if tam <= memoria_ate else None
            linhas.append(Linha(tam, len(a), len(b), chave, nome, med.repeticoes, med.mediana, med.media,
                                med.minimo, med.maximo, med.desvio, pico))
    return linhas


def expoente_empirico(linhas: list[Linha], metodo: str) -> float | None:
    """Inclinação da reta log(tempo) × log(n) entre os dois maiores tamanhos: ≈ 1 linear, ≈ 2 quadrático."""
    pts = sorted((l.tamanho, l.mediana_s) for l in linhas if l.metodo == metodo and l.mediana_s > 0)
    if len(pts) < 2:
        return None
    (n1, t1), (n2, t2) = pts[-2], pts[-1]
    return math.log(t2 / t1) / math.log(n2 / n1)


def salvar(linhas: list[Linha], pasta) -> dict[str, Path]:
    """Grava resultados.csv (separador ';'), resultados.json (com ambiente) e os gráficos SVG."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    caminho_csv = pasta / "resultados.csv"
    with caminho_csv.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(list(asdict(linhas[0])))
        for l in linhas:
            w.writerow([str(v).replace(".", ",") if isinstance(v, float) else ("" if v is None else v)
                        for v in asdict(l).values()])
    caminho_json = pasta / "resultados.json"
    caminho_json.write_text(json.dumps({"ambiente": ambiente(), "procedimento": __doc__.strip(),
                                        "linhas": [asdict(l) for l in linhas]},
                                       ensure_ascii=False, indent=2), encoding="utf-8")
    caminho_tempo = pasta / "grafico_tempo.svg"
    caminho_tempo.write_text(grafico_svg(linhas, "tempo"), encoding="utf-8")
    caminho_mem = pasta / "grafico_memoria.svg"
    caminho_mem.write_text(grafico_svg(linhas, "memoria"), encoding="utf-8")
    return {"csv": caminho_csv, "json": caminho_json, "tempo": caminho_tempo, "memoria": caminho_mem}


def carregar(pasta) -> list[Linha]:
    dados = json.loads((Path(pasta) / "resultados.json").read_text(encoding="utf-8"))
    return [Linha(**d) for d in dados["linhas"]]


# ---------------------------------------------------------------- gráfico SVG (sem dependências)
CORES = {"preprocessamento": "#7f7f7f", "jaccard": "#1f77b4", "cosseno": "#17becf", "ngramas": "#2ca02c",
         "lcs": "#d62728", "lcs_linear": "#ff9896", "levenshtein": "#9467bd", "levenshtein_linear": "#c5b0d5"}
TRACOS = {"lcs_linear": "6 4", "levenshtein_linear": "6 4", "preprocessamento": "2 3"}


def _fmt_eixo(v: float, tipo: str) -> str:
    if tipo == "tempo":
        for lim, un, k in ((1e-3, "µs", 1e6), (1, "ms", 1e3)):
            if v < lim:
                return f"{v * k:g} {un}"
        return f"{v:g} s"
    for lim, un, k in ((1e3, "B", 1), (1e6, "kB", 1e-3), (1e9, "MB", 1e-6)):
        if v < lim:
            return f"{v * k:g} {un}"
    return f"{v * 1e-9:g} GB"


def grafico_svg(linhas: list[Linha], tipo: str = "tempo", largura: int = 760, altura: int = 470) -> str:
    """Gráfico log-log de tamanho × tempo (ou × pico de memória), um traço por método."""
    campo = "mediana_s" if tipo == "tempo" else "pico_memoria_bytes"
    series: dict[str, list[tuple[int, float]]] = {}
    for l in linhas:
        v = getattr(l, campo)
        if v:
            series.setdefault(l.metodo, []).append((l.tamanho, v))
    xs = [x for s in series.values() for x, _ in s]
    ys = [y for s in series.values() for _, y in s]
    if not xs:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="60"><text x="10" y="30">sem dados</text></svg>'
    ml, mr, mt, mb = 78, 200, 20, 52
    lx0, lx1 = math.floor(math.log10(min(xs))), math.ceil(math.log10(max(xs)))
    ly0, ly1 = math.floor(math.log10(min(ys))), math.ceil(math.log10(max(ys)))
    lx1 = max(lx1, lx0 + 1)
    ly1 = max(ly1, ly0 + 1)
    W, H = largura - ml - mr, altura - mt - mb
    px = lambda x: ml + (math.log10(x) - lx0) / (lx1 - lx0) * W  # noqa: E731
    py = lambda y: mt + H - (math.log10(y) - ly0) / (ly1 - ly0) * H  # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
         f'font-family="Times New Roman, serif" font-size="13">',
         f'<rect x="{ml}" y="{mt}" width="{W}" height="{H}" fill="#fff" stroke="#000"/>']
    for d in range(ly0, ly1 + 1):
        for k in range(1, 10):
            y = k * 10 ** d
            if d == ly1 and k > 1:
                break
            yy = py(y)
            o.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{ml + W}" y2="{yy:.1f}" stroke="{"#bbb" if k == 1 else "#eee"}"/>')
            if k == 1:
                o.append(f'<text x="{ml - 6}" y="{yy + 4:.1f}" text-anchor="end">{_fmt_eixo(y, tipo)}</text>')
    marcas = sorted({x for x in xs})
    for d in range(lx0, lx1 + 1):
        for k in range(1, 10):
            x = k * 10 ** d
            if x < 10 ** lx0 or x > 10 ** lx1:
                continue
            xx = px(x)
            o.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt + H}" stroke="{"#bbb" if k == 1 else "#eee"}"/>')
    for x in marcas:
        o.append(f'<text x="{px(x):.1f}" y="{mt + H + 18}" text-anchor="middle">{x}</text>')
    o.append(f'<text x="{ml + W / 2}" y="{altura - 10}" text-anchor="middle">tamanho da entrada (tokens do texto 1), escala log</text>')
    rot_y = "tempo (mediana), escala log" if tipo == "tempo" else "pico de memória (tracemalloc), escala log"
    o.append(f'<text transform="translate(16,{mt + H / 2}) rotate(-90)" text-anchor="middle">{rot_y}</text>')
    o.append(f'<rect x="{ml}" y="{mt}" width="{W}" height="{H}" fill="none" stroke="#000"/>')
    ly = mt + 6
    for chave, pts in series.items():
        pts.sort()
        cor = CORES.get(chave, "#000")
        traco = f' stroke-dasharray="{TRACOS[chave]}"' if chave in TRACOS else ""
        caminho = " ".join(f"{'M' if i == 0 else 'L'}{px(x):.1f},{py(y):.1f}" for i, (x, y) in enumerate(pts))
        o.append(f'<path d="{caminho}" fill="none" stroke="{cor}" stroke-width="2"{traco}/>')
        for x, y in pts:
            o.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="3.2" fill="{cor}"/>')
        nome = METODOS_EXPERIMENTO[chave][0] if chave in METODOS_EXPERIMENTO else "Normalização + tokenização"
        o.append(f'<line x1="{ml + W + 14}" y1="{ly + 6}" x2="{ml + W + 40}" y2="{ly + 6}" stroke="{cor}" stroke-width="2.5"{traco}/>')
        o.append(f'<text x="{ml + W + 46}" y="{ly + 10}">{nome}</text>')
        ly += 22
    o.append("</svg>")
    return "".join(o)


def tabela_texto(linhas: list[Linha]) -> str:
    """Tabela-resumo para o terminal: mediana por método e tamanho, mais o expoente empírico."""
    tamanhos = sorted({l.tamanho for l in linhas})
    chaves = list(dict.fromkeys(l.metodo for l in linhas))
    from .medicao import formatar_tempo
    cab = f"{'Método':<28}" + "".join(f"{t:>11}" for t in tamanhos) + "   expoente"
    L = [cab, "-" * len(cab)]
    for c in chaves:
        nome = next(l.nome for l in linhas if l.metodo == c)
        vals = {l.tamanho: l.mediana_s for l in linhas if l.metodo == c}
        exp = expoente_empirico(linhas, c)
        L.append(f"{nome:<28}" + "".join(f"{formatar_tempo(vals[t]) if t in vals else '—':>11}" for t in tamanhos)
                 + (f"   {exp:5.2f}" if exp is not None else ""))
    return "\n".join(L)
