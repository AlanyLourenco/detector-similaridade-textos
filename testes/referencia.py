"""Código de referência da seção 17 da especificação, transcrito sem alterações nas funções.

Usado apenas pelos testes, como oráculo: a implementação do projeto deve produzir os mesmos
valores na configuração padrão.
"""
import math
import re
import unicodedata
from collections import Counter


def remover_acentos(texto):
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def normalizar(texto):
    texto = remover_acentos(texto.lower())
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def tokenizar(texto):
    texto = normalizar(texto)
    return texto.split() if texto else []


def similaridade_jaccard(tokens1, tokens2):
    a, b = set(tokens1), set(tokens2)
    uniao = a | b
    if not uniao:
        return 1.0
    return len(a & b) / len(uniao)


def similaridade_cosseno(tokens1, tokens2):
    f1, f2 = Counter(tokens1), Counter(tokens2)
    palavras = set(f1) | set(f2)
    produto = sum(f1.get(p, 0) * f2.get(p, 0) for p in palavras)
    norma1 = math.sqrt(sum(v * v for v in f1.values()))
    norma2 = math.sqrt(sum(v * v for v in f2.values()))
    if norma1 == 0 or norma2 == 0:
        return 0.0
    return produto / (norma1 * norma2)


def comprimento_lcs(a, b):
    n, m = len(a), len(b)
    matriz = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if a[i - 1] == b[j - 1]:
                matriz[i][j] = matriz[i - 1][j - 1] + 1
            else:
                matriz[i][j] = max(matriz[i - 1][j], matriz[i][j - 1])
    return matriz[n][m]


def similaridade_lcs(a, b):
    maior = max(len(a), len(b))
    if maior == 0:
        return 1.0
    return comprimento_lcs(a, b) / maior


def distancia_levenshtein(a, b):
    n, m = len(a), len(b)
    matriz = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        matriz[i][0] = i
    for j in range(m + 1):
        matriz[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            custo = 0 if a[i - 1] == b[j - 1] else 1
            matriz[i][j] = min(matriz[i - 1][j] + 1, matriz[i][j - 1] + 1, matriz[i - 1][j - 1] + custo)
    return matriz[n][m]


def similaridade_levenshtein(a, b):
    maior = max(len(a), len(b))
    if maior == 0:
        return 1.0
    return 1.0 - distancia_levenshtein(a, b) / maior


def gerar_ngramas(tokens, n):
    if n <= 0 or len(tokens) < n:
        return []
    return [tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]


def ngramas_comuns(a, b, n=3):
    return sorted(set(gerar_ngramas(a, n)) & set(gerar_ngramas(b, n)))
