"""Métodos de similaridade (RF05–RF10), implementados apenas com a biblioteca padrão.

Notação: a e b são as listas de tokens, n = len(a) e m = len(b).

| Método       | Medida normalizada            | Tempo       | Espaço (versão)              |
|--------------|-------------------------------|-------------|------------------------------|
| Jaccard      | |A ∩ B| / |A ∪ B|             | O(n + m)*   | O(n + m)                     |
| Cosseno      | (A · B) / (‖A‖ ‖B‖)           | O(n + m)*   | O(v)                         |
| LCS          | LCS(a, b) / max(n, m)         | O(nm)       | O(nm) matriz · O(min) linear |
| Levenshtein  | 1 − d(a, b) / max(n, m)       | O(nm)       | O(nm) matriz · O(min) linear |
| n-gramas     | conjunto de n-gramas comuns   | O(n + m)*   | O(n + m) janelas             |

* tempo médio esperado, supondo operações de hash em O(1); v = tokens distintos.

Convenções para entradas vazias (T02): Jaccard, LCS e Levenshtein valem 1 (100%) quando os
dois textos não têm tokens; o cosseno vale 0, pois o vetor nulo não tem direção.
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Sequence

Tokens = Sequence[str]


# --------------------------------------------------------------------------- Jaccard (RF05)
def interseccao_uniao(a: Tokens, b: Tokens) -> tuple[set, set]:
    """Conjuntos A ∩ B e A ∪ B dos tokens distintos."""
    ca, cb = set(a), set(b)
    return ca & cb, ca | cb


def similaridade_jaccard(a: Tokens, b: Tokens) -> float:
    """J(A, B) = |A ∩ B| / |A ∪ B|; 1.0 se ambos os conjuntos forem vazios."""
    inter, uniao = interseccao_uniao(a, b)
    if not uniao:
        return 1.0
    return len(inter) / len(uniao)


# --------------------------------------------------------------------------- Cosseno (RF06)
def produto_e_normas(a: Tokens, b: Tokens) -> tuple[int, float, float]:
    """Produto escalar dos vetores de frequência e as duas normas euclidianas."""
    f1, f2 = Counter(a), Counter(b)
    menor, maior = (f1, f2) if len(f1) <= len(f2) else (f2, f1)
    produto = sum(freq * maior[p] for p, freq in menor.items())   # só as dimensões não nulas nos dois
    norma1 = math.sqrt(sum(v * v for v in f1.values()))
    norma2 = math.sqrt(sum(v * v for v in f2.values()))
    return produto, norma1, norma2


def similaridade_cosseno(a: Tokens, b: Tokens) -> float:
    """cos(A, B) = (A · B) / (‖A‖ ‖B‖); 0.0 se algum vetor for nulo."""
    produto, n1, n2 = produto_e_normas(a, b)
    if n1 == 0 or n2 == 0:
        return 0.0
    return min(1.0, produto / (n1 * n2))   # min() absorve arredondamento como 1.0000000000000002


# --------------------------------------------------------------------------- LCS (RF07)
def matriz_lcs(a: Tokens, b: Tokens) -> list[list[int]]:
    """Matriz L de (n+1)×(m+1): L[i][j] = LCS dos prefixos a[:i] e b[:j]."""
    n, m = len(a), len(b)
    L = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        ai, linha, ant = a[i - 1], L[i], L[i - 1]
        for j in range(1, m + 1):
            if ai == b[j - 1]:
                linha[j] = ant[j - 1] + 1
            else:
                linha[j] = ant[j] if ant[j] >= linha[j - 1] else linha[j - 1]
    return L


def comprimento_lcs(a: Tokens, b: Tokens) -> int:
    """Comprimento da LCS pela matriz completa: O(nm) de tempo e de memória."""
    return matriz_lcs(a, b)[len(a)][len(b)]


def comprimento_lcs_linear(a: Tokens, b: Tokens) -> int:
    """Mesmo resultado guardando só duas linhas: O(nm) de tempo, O(min(n, m)) de memória."""
    if len(b) > len(a):
        a, b = b, a                       # b passa a ser a sequência menor (colunas)
    m = len(b)
    ant = [0] * (m + 1)
    for ai in a:
        atual = [0] * (m + 1)
        for j in range(1, m + 1):
            if ai == b[j - 1]:
                atual[j] = ant[j - 1] + 1
            else:
                atual[j] = ant[j] if ant[j] >= atual[j - 1] else atual[j - 1]
        ant = atual
    return ant[m]


def reconstruir_lcs(a: Tokens, b: Tokens, L: list[list[int]] | None = None) -> list[tuple[int, int]]:
    """Uma LCS (extensão da seção 14), como pares de índices (i em a, j em b), em ordem crescente."""
    L = L if L is not None else matriz_lcs(a, b)
    i, j, pares = len(a), len(b), []
    while i > 0 and j > 0:
        if a[i - 1] == b[j - 1]:
            pares.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif L[i - 1][j] >= L[i][j - 1]:
            i -= 1
        else:
            j -= 1
    pares.reverse()
    return pares


def similaridade_lcs(a: Tokens, b: Tokens, linear: bool = False) -> float:
    """LCS(a, b) / max(n, m); 1.0 para dois textos vazios."""
    maior = max(len(a), len(b))
    if maior == 0:
        return 1.0
    lcs = comprimento_lcs_linear(a, b) if linear else comprimento_lcs(a, b)
    return lcs / maior


# --------------------------------------------------------------------------- Levenshtein (RF08)
def matriz_levenshtein(a: Tokens, b: Tokens) -> list[list[int]]:
    """Matriz D de (n+1)×(m+1): D[i][j] = distância entre a[:i] e b[:j]."""
    n, m = len(a), len(b)
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        D[i][0] = i
    for j in range(m + 1):
        D[0][j] = j
    for i in range(1, n + 1):
        ai, linha, ant = a[i - 1], D[i], D[i - 1]
        for j in range(1, m + 1):
            custo = 0 if ai == b[j - 1] else 1
            linha[j] = min(ant[j] + 1,            # remoção
                           linha[j - 1] + 1,      # inserção
                           ant[j - 1] + custo)    # substituição (ou manutenção)
    return D


def distancia_levenshtein(a: Tokens, b: Tokens) -> int:
    """Distância de edição pela matriz completa: O(nm) de tempo e de memória."""
    return matriz_levenshtein(a, b)[len(a)][len(b)]


def distancia_levenshtein_linear(a: Tokens, b: Tokens) -> int:
    """Mesma distância com duas linhas: O(nm) de tempo, O(min(n, m)) de memória (seção 14)."""
    if len(b) > len(a):
        a, b = b, a                       # a distância é simétrica
    m = len(b)
    ant = list(range(m + 1))
    for i, ai in enumerate(a, 1):
        atual = [i] + [0] * m
        for j in range(1, m + 1):
            custo = 0 if ai == b[j - 1] else 1
            atual[j] = min(ant[j] + 1, atual[j - 1] + 1, ant[j - 1] + custo)
        ant = atual
    return ant[m]


def operacoes_edicao(a: Tokens, b: Tokens, D: list[list[int]] | None = None) -> list[tuple[str, str, str]]:
    """Sequência mínima de operações que transforma a em b (extensão).

    Cada item é (operação, token de a, token de b), com operação em
    {"manter", "substituir", "remover", "inserir"}.
    """
    D = D if D is not None else matriz_levenshtein(a, b)
    i, j, ops = len(a), len(b), []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (0 if a[i - 1] == b[j - 1] else 1):
            ops.append(("manter" if a[i - 1] == b[j - 1] else "substituir", a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            ops.append(("remover", a[i - 1], ""))
            i -= 1
        else:
            ops.append(("inserir", "", b[j - 1]))
            j -= 1
    ops.reverse()
    return ops


def similaridade_levenshtein(a: Tokens, b: Tokens, linear: bool = False) -> float:
    """1 − d(a, b) / max(n, m); 1.0 para dois textos vazios."""
    maior = max(len(a), len(b))
    if maior == 0:
        return 1.0
    d = distancia_levenshtein_linear(a, b) if linear else distancia_levenshtein(a, b)
    return 1.0 - d / maior


# --------------------------------------------------------------------------- n-gramas (RF10)
def validar_n(n) -> int:
    """Valida o tamanho do n-grama para a interface (T07): inteiro positivo."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise ValueError(f"n deve ser um número inteiro positivo (recebido: {n!r}).")
    if n <= 0:
        raise ValueError(f"n deve ser um número inteiro positivo (recebido: {n}).")
    return n


def gerar_ngramas(tokens: Tokens, n: int) -> list[tuple[str, ...]]:
    """Todas as janelas contíguas de n tokens; lista vazia se n ≤ 0 ou se houver menos de n tokens."""
    if not isinstance(n, int) or n <= 0 or len(tokens) < n:
        return []
    return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def ngramas_comuns(a: Tokens, b: Tokens, n: int = 3) -> list[tuple[str, ...]]:
    """n-gramas distintos presentes nos dois textos, em ordem alfabética (comparação por conjuntos)."""
    return sorted(set(gerar_ngramas(a, n)) & set(gerar_ngramas(b, n)))


def similaridade_ngramas(a: Tokens, b: Tokens, n: int = 3) -> float:
    """Jaccard sobre os conjuntos de n-gramas (medida complementar; 1.0 se ambos forem vazios)."""
    ga, gb = set(gerar_ngramas(a, n)), set(gerar_ngramas(b, n))
    uniao = ga | gb
    if not uniao:
        return 1.0
    return len(ga & gb) / len(uniao)
