"""Orquestração: entrada → normalização → tokenização → métodos → medição → resultado.

`comparar()` devolve um ResultadoComparacao com tudo o que o relatório precisa (RF12):
quantidade de tokens, medidas, medidas brutas, tempos, n-gramas comuns, uma LCS
reconstruída, a sequência de edições, a configuração usada e o ambiente de execução.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import metodos as M
from .medicao import Medicao, ambiente, medir
from .preprocessamento import PADRAO, ConfigNormalizacao, tokenizar

# Acima deste número de células (n·m) os detalhes (LCS reconstruída e edições) não são
# calculados automaticamente, pois exigiriam outra matriz O(nm) só para exibição.
LIMITE_DETALHES = 4_000_000
# A partir deste número de células, o relatório alerta sobre o custo quadrático (RNF05).
LIMITE_AVISO_QUADRATICO = 1_000_000


@dataclass(frozen=True)
class DescricaoMetodo:
    chave: str
    nome: str
    formula: str
    aspecto: str           # o que a medida captura (RNF08)
    ignora: str            # o que a medida não captura
    tempo: str
    espaco: str


DESCRICOES = {
    "jaccard": DescricaoMetodo(
        "jaccard", "Jaccard", "|A ∩ B| / |A ∪ B|",
        "a presença de palavras (vocabulário compartilhado)", "a frequência e a ordem",
        "O(n + m) esperado", "O(n + m)"),
    "cosseno": DescricaoMetodo(
        "cosseno", "Cosseno", "(A · B) / (‖A‖ · ‖B‖)",
        "a proporção entre as frequências das palavras", "a ordem das palavras",
        "O(n + m) esperado", "O(v)"),
    "lcs": DescricaoMetodo(
        "lcs", "LCS", "LCS(T1, T2) / max(n, m)",
        "a ordem relativa das palavras, sem exigir que sejam vizinhas", "a contiguidade e as palavras fora da subsequência",
        "O(nm)", "O(nm) matriz · O(min(n, m)) linear"),
    "levenshtein": DescricaoMetodo(
        "levenshtein", "Levenshtein", "1 − d(T1, T2) / max(n, m)",
        "o esforço de edição (inserções, remoções e substituições de tokens)", "a semelhança entre palavras diferentes (toda troca custa 1)",
        "O(nm)", "O(nm) matriz · O(min(n, m)) linear"),
}
ORDEM_METODOS = ("jaccard", "cosseno", "lcs", "levenshtein")


@dataclass
class ResultadoMetodo:
    chave: str
    valor: float                   # medida normalizada em [0, 1] (RF09)
    bruto: str                     # medida antes da normalização, ex.: "3/5" ou "d = 4"
    medicao: Medicao

    @property
    def descricao(self) -> DescricaoMetodo:
        return DESCRICOES[self.chave]

    @property
    def percentual(self) -> float:
        return self.valor * 100


@dataclass
class ResultadoComparacao:
    rotulo1: str
    rotulo2: str
    tokens1: list[str]
    tokens2: list[str]
    config: ConfigNormalizacao
    n: int
    memoria: str
    repeticoes: int
    metodos: list[ResultadoMetodo]
    ngramas: list[tuple[str, ...]]
    ngramas_distintos: tuple[int, int]
    tempo_preprocessamento: Medicao
    tempo_ngramas: Medicao
    lcs_pares: list[tuple[int, int]] | None
    edicoes: list[tuple[str, str, str]] | None
    avisos: list[str] = field(default_factory=list)
    ambiente: dict[str, str] = field(default_factory=dict)

    def metodo(self, chave: str) -> ResultadoMetodo:
        return next(r for r in self.metodos if r.chave == chave)

    @property
    def lcs_tokens(self) -> list[str]:
        return [self.tokens1[i] for i, _ in (self.lcs_pares or [])]

    def como_dict(self) -> dict:
        """Representação serializável (JSON) do resultado."""
        return {
            "textos": {self.rotulo1: len(self.tokens1), self.rotulo2: len(self.tokens2)},
            "normalizacao": self.config.descricao(),
            "parametros": {"n": self.n, "memoria": self.memoria, "repeticoes": self.repeticoes},
            "metodos": [{
                "metodo": r.descricao.nome, "percentual": round(r.percentual, 4), "bruto": r.bruto,
                "formula": r.descricao.formula, "tempo_mediana_s": r.medicao.mediana,
                "tempos_s": r.medicao.tempos} for r in self.metodos],
            "ngramas_comuns": [" ".join(g) for g in self.ngramas],
            "ngramas_distintos": list(self.ngramas_distintos),
            "lcs": self.lcs_tokens if self.lcs_pares is not None else None,
            "edicoes": ([{"op": o, "t1": x, "t2": y} for o, x, y in self.edicoes]
                        if self.edicoes is not None else None),
            "tempos_s": {"preprocessamento": self.tempo_preprocessamento.mediana,
                         "ngramas": self.tempo_ngramas.mediana},
            "avisos": self.avisos,
            "ambiente": self.ambiente,
        }


def _tokenizar_ambos(t1: str, t2: str, config: ConfigNormalizacao):
    return tokenizar(t1, config), tokenizar(t2, config)


def comparar(texto1: str, texto2: str, *, config: ConfigNormalizacao = PADRAO, n: int = 3,
             metodos: tuple[str, ...] = ORDEM_METODOS, repeticoes: int = 1, memoria: str = "matricial",
             detalhar: bool | None = None, rotulos: tuple[str, str] = ("Texto 1", "Texto 2"),
             ) -> ResultadoComparacao:
    """Compara dois textos com os métodos selecionados.

    memoria   -- "matricial" (matriz completa, como no código de referência) ou "linear"
                 (duas linhas, O(min(n, m)) de memória); o resultado numérico é o mesmo.
    detalhar  -- reconstruir uma LCS e as operações de edição; None = automático (só se n·m
                 não passar de LIMITE_DETALHES).
    """
    M.validar_n(n)
    if repeticoes < 1:
        raise ValueError("o número de repetições deve ser pelo menos 1.")
    if memoria not in ("matricial", "linear"):
        raise ValueError("memória deve ser 'matricial' ou 'linear'.")
    desconhecidos = [m for m in metodos if m not in DESCRICOES]
    if desconhecidos:
        raise ValueError(f"método(s) desconhecido(s): {', '.join(desconhecidos)}. "
                         f"Use: {', '.join(ORDEM_METODOS)}.")

    (a, b), t_pre = medir(_tokenizar_ambos, texto1, texto2, config, repeticoes=repeticoes)
    linear = memoria == "linear"
    funcoes: dict[str, Callable] = {
        "jaccard": M.similaridade_jaccard,
        "cosseno": M.similaridade_cosseno,
        "lcs": lambda x, y: M.similaridade_lcs(x, y, linear=linear),
        "levenshtein": lambda x, y: M.similaridade_levenshtein(x, y, linear=linear),
    }

    resultados = []
    for chave in ORDEM_METODOS:
        if chave not in metodos:
            continue
        valor, med = medir(funcoes[chave], a, b, repeticoes=repeticoes)
        resultados.append(ResultadoMetodo(chave, valor, _bruto(chave, valor, a, b), med))

    ngramas, t_ng = medir(M.ngramas_comuns, a, b, n, repeticoes=repeticoes)
    distintos = (len(set(M.gerar_ngramas(a, n))), len(set(M.gerar_ngramas(b, n))))

    celulas = len(a) * len(b)
    if detalhar is None:
        detalhar = celulas <= LIMITE_DETALHES
    lcs_pares = edicoes = None
    if detalhar:
        lcs_pares = M.reconstruir_lcs(a, b)
        edicoes = M.operacoes_edicao(a, b)

    avisos = _avisos(texto1, texto2, a, b, n, celulas, detalhar, memoria, config)
    return ResultadoComparacao(rotulos[0], rotulos[1], a, b, config, n, memoria, repeticoes, resultados,
                               ngramas, distintos, t_pre, t_ng, lcs_pares, edicoes, avisos, ambiente())


def _bruto(chave: str, valor: float, a, b) -> str:
    """Medida antes da normalização, para que o percentual seja verificável (RF09)."""
    if chave == "jaccard":
        inter, uniao = M.interseccao_uniao(a, b)
        return f"|A ∩ B| / |A ∪ B| = {len(inter)}/{len(uniao)}"
    if chave == "cosseno":
        p, n1, n2 = M.produto_e_normas(a, b)
        return f"A · B = {p}; ‖A‖ = {n1:.4f}; ‖B‖ = {n2:.4f}"
    maior = max(len(a), len(b))
    # LCS e d são recuperados do valor normalizado (exatos após o arredondamento), sem refazer O(nm).
    if chave == "lcs":
        return f"LCS = {round(valor * maior)}; max(n, m) = {maior}"
    return f"d = {round((1 - valor) * maior)}; max(n, m) = {maior}"


def _avisos(t1, t2, a, b, n, celulas, detalhar, memoria, config) -> list[str]:
    avisos = []
    for rot, texto, toks in (("1", t1, a), ("2", t2, b)):
        if not (texto or "").strip():
            avisos.append(f"O texto {rot} está vazio.")
        elif not toks:
            avisos.append(f"O texto {rot} não tem tokens após a normalização.")
    if not a and not b:
        avisos.append("Dois textos sem tokens: por convenção Jaccard, LCS e Levenshtein valem 100% "
                      "e o cosseno vale 0% (vetor nulo).")
    elif not a or not b:
        avisos.append("Um dos textos não tem tokens: o cosseno vale 0% por convenção (vetor nulo).")
    if (a or b) and (len(a) < n or len(b) < n):
        avisos.append(f"Há texto com menos de {n} tokens: ele não produz {n}-gramas.")
    if celulas > LIMITE_AVISO_QUADRATICO:
        mb = celulas * 8 / 2**20
        avisos.append(f"LCS e Levenshtein são O(nm): {len(a)} × {len(b)} = {celulas:,} células".replace(",", ".")
                      + (f" (≈ {mb:,.0f} MB por matriz na versão matricial)".replace(",", ".")
                         if memoria == "matricial" else "")
                      + ". Textos grandes podem tornar esses métodos inviáveis (RNF05).")
    if not detalhar and celulas:
        avisos.append("A LCS reconstruída e a sequência de edições não foram calculadas para poupar memória.")
    if config.unidade == "caracteres":
        avisos.append("Comparação por caracteres: os resultados não são comparáveis aos da comparação por palavras.")
    return avisos
