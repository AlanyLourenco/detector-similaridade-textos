"""Detector de Similaridade entre Textos — INF/UFG, Análise e Projeto de Algoritmos.

O núcleo (pré-processamento, métodos, medição e relatórios) usa somente a biblioteca padrão.
"""
__version__ = "1.0.0"

from .analise import ResultadoComparacao, comparar  # noqa: E402,F401
from .entrada import ErroEntrada, ler_arquivo  # noqa: E402,F401
from .metodos import (comprimento_lcs, distancia_levenshtein, gerar_ngramas, ngramas_comuns,  # noqa: E402,F401
                      similaridade_cosseno, similaridade_jaccard, similaridade_lcs, similaridade_levenshtein)
from .preprocessamento import ConfigNormalizacao, normalizar, tokenizar  # noqa: E402,F401
