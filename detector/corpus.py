"""Comparação de todos contra todos num corpus de documentos (extensão da seção 14)."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from . import metodos as M
from .entrada import ErroEntrada, ler_arquivo
from .preprocessamento import PADRAO, ConfigNormalizacao, tokenizar

FUNCOES = {
    "jaccard": M.similaridade_jaccard,
    "cosseno": M.similaridade_cosseno,
    "lcs": lambda a, b: M.similaridade_lcs(a, b, linear=True),
    "levenshtein": lambda a, b: M.similaridade_levenshtein(a, b, linear=True),
}


@dataclass
class ResultadoCorpus:
    nomes: list[str]
    metodo: str
    matriz: list[list[float]]           # simétrica
    pares: list[tuple[float, str, str]]  # do mais ao menos semelhante
    erros: list[str]


def carregar_pasta(pasta) -> tuple[dict[str, str], list[str]]:
    """Lê todos os .txt de uma pasta; arquivos ilegíveis viram mensagens de erro, não exceções."""
    p = Path(pasta)
    if not p.is_dir():
        raise ErroEntrada(f"Pasta não encontrada: '{p}'.")
    textos, erros = {}, []
    for arq in sorted(p.glob("*.txt")):
        try:
            textos[arq.name] = ler_arquivo(arq)
        except ErroEntrada as exc:
            erros.append(str(exc))
    return textos, erros


def comparar_corpus(textos: dict[str, str], metodo: str = "jaccard",
                    config: ConfigNormalizacao = PADRAO) -> ResultadoCorpus:
    """Matriz de similaridade entre todos os pares (k documentos → k(k−1)/2 comparações)."""
    if metodo not in FUNCOES:
        raise ValueError(f"método desconhecido: {metodo}. Use: {', '.join(FUNCOES)}.")
    nomes = list(textos)
    tokens = {nm: tokenizar(textos[nm], config) for nm in nomes}
    k = len(nomes)
    matriz = [[0.0] * k for _ in range(k)]
    for i, nm in enumerate(nomes):            # diagonal calculada (o cosseno de um texto vazio é 0)
        matriz[i][i] = FUNCOES[metodo](tokens[nm], tokens[nm])
    pares = []
    for i, j in combinations(range(k), 2):
        v = FUNCOES[metodo](tokens[nomes[i]], tokens[nomes[j]])
        matriz[i][j] = matriz[j][i] = v
        pares.append((v, nomes[i], nomes[j]))
    pares.sort(key=lambda t: (-t[0], t[1], t[2]))
    return ResultadoCorpus(nomes, metodo, matriz, pares, [])


def gerar_texto_corpus(r: ResultadoCorpus, max_pares: int = 10) -> str:
    curtos = [f"D{i + 1}" for i in range(len(r.nomes))]
    L = [f"CORPUS: {len(r.nomes)} documentos, método {r.metodo} ({len(r.pares)} pares)", ""]
    L += [f"  {c} = {nm}" for c, nm in zip(curtos, r.nomes)]
    L.append("")
    L.append("      " + "".join(f"{c:>8}" for c in curtos))
    for c, linha in zip(curtos, r.matriz):
        L.append(f"{c:>6}" + "".join(f"{v * 100:7.1f}%" for v in linha))
    L.append("")
    L.append("Pares mais semelhantes:")
    for v, a, b in r.pares[:max_pares]:
        L.append(f"  {v * 100:6.2f}%  {a}  ×  {b}")
    for e in r.erros:
        L.append("! " + e)
    return "\n".join(L)
