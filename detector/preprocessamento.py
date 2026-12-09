"""Pré-processamento: normalização configurável (RF03) e tokenização (RF04).

Regra padrão (a mesma do código de referência da especificação, seção 17):
    1. converter para minúsculas;
    2. remover acentos: decomposição Unicode NFD e descarte das marcas combinantes
       (categoria "Mn"), de modo que "ação" → "acao" e "ç" → "c";
    3. trocar todo caractere que não seja letra, dígito ou espaço por um espaço;
    4. reduzir sequências de espaços a um único espaço e aparar as bordas;
    5. separar por espaços.

Cada etapa pode ser desligada, e a configuração usada é sempre registrada no
relatório, porque a normalização altera os resultados (seção 16 da especificação).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Palavras muito frequentes do português (extensão da seção 14). Ficam desligadas por padrão.
STOPWORDS_PT = frozenset("""
a o as os um uma uns umas de da do das dos dum duma em na no nas nos num numa por pela pelo
pelas pelos para pra com sem sob sobre e ou mas nem que se ao aos à às é são ser sendo foi
foram era eram está estão como mais menos muito muita muitos muitas já também não sim seu sua
seus suas meu minha teu tua nosso nossa ele ela eles elas eu tu nós vós você vocês isso isto
este esta estes estas esse essa esses essas aquele aquela aquilo lhe lhes me te nos vos entre
até quando onde qual quais quem cujo cuja há ter tem têm tinha pode podem deve devem
""".split())

UNIDADES = ("palavras", "caracteres")

_ESPACOS = re.compile(r"\s+")
_NAO_PALAVRA = re.compile(r"[^\w\s]|_")          # pontuação e símbolos (o "_" conta como pontuação)
_PALAVRA_OU_SINAL = re.compile(r"\w+|[^\w\s]")    # usado quando a pontuação é mantida


@dataclass(frozen=True)
class ConfigNormalizacao:
    """Opções de normalização e tokenização."""
    minusculas: bool = True
    remover_acentos: bool = True
    remover_pontuacao: bool = True
    remover_stopwords: bool = False
    unidade: str = "palavras"          # "palavras" (padrão) ou "caracteres" (extensão)

    def __post_init__(self):
        if self.unidade not in UNIDADES:
            raise ValueError(f"unidade inválida: {self.unidade!r} (use 'palavras' ou 'caracteres')")

    def descricao(self) -> list[str]:
        """Descrição legível da normalização, incluída em todo relatório (RF03, RNF06)."""
        sim = lambda b: "sim" if b else "não"  # noqa: E731
        return [
            f"minúsculas: {sim(self.minusculas)}",
            f"remoção de acentos (NFD, descarte de marcas): {sim(self.remover_acentos)}",
            f"remoção de pontuação e símbolos: {sim(self.remover_pontuacao)}"
            + ("" if self.remover_pontuacao else " (sinais viram tokens próprios)"),
            f"remoção de stopwords: {sim(self.remover_stopwords)}"
            + (f" ({len(STOPWORDS_PT)} palavras)" if self.remover_stopwords else ""),
            f"unidade de comparação: {self.unidade}",
        ]


PADRAO = ConfigNormalizacao()


def remover_acentos(texto: str) -> str:
    """Remove acentos e cedilha: decompõe (NFD) e descarta as marcas combinantes."""
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def normalizar(texto: str, config: ConfigNormalizacao = PADRAO) -> str:
    """Aplica a normalização configurada e devolve o texto com espaços simples."""
    if texto is None:
        texto = ""
    if config.minusculas:
        texto = texto.lower()
    if config.remover_acentos:
        texto = remover_acentos(texto)
    else:
        texto = unicodedata.normalize("NFC", texto)   # "é" composto e decomposto viram o mesmo token
    if config.remover_pontuacao:
        texto = _NAO_PALAVRA.sub(" ", texto)
    return _ESPACOS.sub(" ", texto).strip()


def _stopwords(config: ConfigNormalizacao) -> frozenset[str]:
    """Stopwords passadas pela mesma normalização do texto, para que a comparação seja coerente."""
    return frozenset(normalizar(p, config) for p in STOPWORDS_PT)


def tokenizar(texto: str, config: ConfigNormalizacao = PADRAO) -> list[str]:
    """Converte o texto numa lista ordenada de tokens (RF04)."""
    norm = normalizar(texto, config)
    if not norm:
        return []
    if config.unidade == "caracteres":
        if config.remover_stopwords:
            palavras = [p for p in norm.split() if p not in _stopwords(config)]
            norm = " ".join(palavras)
        return list(norm)
    tokens = norm.split() if config.remover_pontuacao else _PALAVRA_OU_SINAL.findall(norm)
    if config.remover_stopwords:
        sw = _stopwords(config)
        tokens = [t for t in tokens if t not in sw]
    return tokens
