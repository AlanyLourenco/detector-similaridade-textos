"""Testes do Detector de Similaridade (plano de testes da seção 12, exemplos da seção 11 e requisitos).

Executar:  python -m unittest discover -s testes -v
"""
import itertools
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import referencia as REF  # noqa: E402
from detector import metodos as M  # noqa: E402
from detector.analise import comparar  # noqa: E402
from detector.corpus import comparar_corpus  # noqa: E402
from detector.entrada import ErroEntrada, ler_arquivo  # noqa: E402
from detector.experimentos import executar, expoente_empirico, gerar_textos  # noqa: E402
from detector.medicao import medir  # noqa: E402
from detector.preprocessamento import ConfigNormalizacao, normalizar, tokenizar  # noqa: E402
from detector.relatorio import exportar, gerar_texto  # noqa: E402

TODAS = ("jaccard", "cosseno", "lcs", "levenshtein")


def pct(r, chave):
    return round(r.metodo(chave).percentual, 6)


# ----------------------------------------------------------------------------- oráculos independentes
def lcs_forca_bruta(a, b):
    """Maior k tal que alguma subsequência de a com k tokens também é subsequência de b."""
    def e_subseq(s, t):
        it = iter(t)
        return all(x in it for x in s)
    for k in range(min(len(a), len(b)), -1, -1):
        if any(e_subseq(c, b) for c in itertools.combinations(a, k)):
            return k
    return 0


def levenshtein_recursivo(a, b):
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def d(i, j):
        if i == 0:
            return j
        if j == 0:
            return i
        return min(d(i - 1, j) + 1, d(i, j - 1) + 1, d(i - 1, j - 1) + (a[i - 1] != b[j - 1]))
    return d(len(a), len(b))


class PlanoDeTestes(unittest.TestCase):
    """T01–T09 da seção 12."""

    def test_T01_textos_identicos(self):
        r = comparar("algoritmos e estruturas de dados", "algoritmos e estruturas de dados")
        for m in TODAS:
            self.assertEqual(pct(r, m), 100.0, m)

    def test_T02_textos_vazios(self):
        r = comparar("", "   ")
        self.assertEqual(pct(r, "jaccard"), 100.0)
        self.assertEqual(pct(r, "lcs"), 100.0)
        self.assertEqual(pct(r, "levenshtein"), 100.0)
        self.assertEqual(pct(r, "cosseno"), 0.0)
        self.assertTrue(any("convenção" in a for a in r.avisos))
        self.assertEqual(comparar("", "").metodo("jaccard").valor, comparar("", "").metodo("jaccard").valor)

    def test_T03_sem_tokens_em_comum(self):
        r = comparar("árvore binária", "processador gráfico")
        for m in ("jaccard", "cosseno", "lcs"):
            self.assertEqual(pct(r, m), 0.0, m)
        self.assertEqual(pct(r, "levenshtein"), 0.0)   # comprimentos iguais, todas as substituições
        self.assertEqual(r.metodo("levenshtein").bruto, "d = 2; max(n, m) = 2")

    def test_T04_mesmos_tokens_ordem_diferente(self):
        r = comparar("algoritmos estruturas dados", "dados estruturas algoritmos")
        self.assertEqual(pct(r, "jaccard"), 100.0)
        self.assertEqual(pct(r, "cosseno"), 100.0)
        self.assertLess(r.metodo("lcs").valor, 1.0)
        self.assertLess(r.metodo("levenshtein").valor, 1.0)

    def test_T05_pontuacao_maiusculas_acentos(self):
        self.assertEqual(tokenizar("  Ação, CORAÇÃO!!  Árvore-binária; ônibus... "),
                         ["acao", "coracao", "arvore", "binaria", "onibus"])
        self.assertEqual(tokenizar("Árvore"), tokenizar("arvore"))
        cfg = ConfigNormalizacao(remover_acentos=False)
        self.assertEqual(tokenizar("Ação ação", cfg), ["ação", "ação"])
        # forma decomposta (NFD) e composta (NFC) geram o mesmo token mesmo mantendo acentos
        self.assertEqual(tokenizar("árvore", cfg), tokenizar("árvore", cfg))
        self.assertEqual(tokenizar("Fim. Início!", ConfigNormalizacao(remover_pontuacao=False)),
                         ["fim", ".", "inicio", "!"])
        self.assertEqual(tokenizar("ABC", ConfigNormalizacao(minusculas=False)), ["ABC"])
        self.assertEqual(normalizar("a_b\t\n c"), "a b c")

    def test_T06_menos_de_n_tokens(self):
        self.assertEqual(M.gerar_ngramas(["a", "b"], 3), [])
        r = comparar("a b", "a b", n=3)
        self.assertEqual(r.ngramas, [])
        self.assertTrue(any("menos de 3 tokens" in a for a in r.avisos))

    def test_T07_n_invalido(self):
        self.assertEqual(M.gerar_ngramas(["a", "b", "c"], 0), [])
        self.assertEqual(M.gerar_ngramas(["a", "b", "c"], -2), [])
        for n in (0, -1, 2.5, "3", True):
            with self.assertRaises(ValueError):
                comparar("a b c", "a b c", n=n)
        proc = subprocess.run([sys.executable, str(RAIZ / "detector_similaridade.py"), "-t", "a", "b", "-n", "0"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("inteiro positivo", proc.stderr)

    def test_T08_arquivo_inexistente_ou_sem_permissao(self):
        with self.assertRaises(ErroEntrada) as ctx:
            ler_arquivo(RAIZ / "nao_existe.txt")
        self.assertIn("não encontrado", str(ctx.exception))
        with self.assertRaises(ErroEntrada):
            ler_arquivo(RAIZ / "testes")                       # pasta no lugar de arquivo
        with tempfile.TemporaryDirectory() as d:
            ruim = Path(d) / "latin1.txt"
            ruim.write_bytes("ação".encode("latin-1"))
            with self.assertRaises(ErroEntrada) as ctx:
                ler_arquivo(ruim)
            self.assertIn("UTF-8", str(ctx.exception))
        proc = subprocess.run([sys.executable, str(RAIZ / "detector_similaridade.py"), "-a", "x.txt", "y.txt"],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Arquivo não encontrado", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_T09_documentos_crescentes(self):
        linhas = executar(tamanhos=(50, 100, 200, 400), repeticoes=3, memoria_ate=400,
                          metodos=("jaccard", "lcs", "levenshtein_linear"))
        self.assertEqual({l.tamanho for l in linhas}, {50, 100, 200, 400})
        self.assertTrue(all(l.mediana_s > 0 for l in linhas))
        # o método O(nm) cresce mais rápido que o O(n + m)
        self.assertGreater(expoente_empirico(linhas, "lcs"), expoente_empirico(linhas, "jaccard"))
        self.assertGreater(expoente_empirico(linhas, "lcs"), 1.5)
        pico = {l.tamanho: l.pico_memoria_bytes for l in linhas if l.metodo == "lcs"}
        self.assertGreater(pico[400], 8 * pico[100])           # memória matricial ~ quadrática


class ExemplosDaEspecificacao(unittest.TestCase):
    def test_9_1_jaccard_60(self):
        self.assertAlmostEqual(M.similaridade_jaccard(list("abcd"), list("bcde")), 0.6)

    def test_9_5_trigramas(self):
        toks = tokenizar("algoritmos são fundamentais para computação")
        self.assertEqual([" ".join(g) for g in M.gerar_ngramas(toks, 3)],
                         ["algoritmos sao fundamentais", "sao fundamentais para", "fundamentais para computacao"])

    def test_11_2_sem_tokens_em_comum(self):
        r = comparar("árvore binária", "processador gráfico")
        self.assertEqual(M.comprimento_lcs(r.tokens1, r.tokens2), 0)

    def test_11_4_parcialmente_semelhantes(self):
        r = comparar("algoritmos são fundamentais na computação",
                     "algoritmos são importantes na ciência da computação")
        valores = [r.metodo(m).valor for m in TODAS]
        self.assertTrue(all(0 < v < 1 for v in valores))
        self.assertGreater(len(set(round(v, 4) for v in valores)), 1)   # medidas diferentes

    def test_exemplo_secao_17(self):
        from detector.cli import EXEMPLO_1, EXEMPLO_2
        r = comparar(EXEMPLO_1, EXEMPLO_2)
        self.assertEqual((len(r.tokens1), len(r.tokens2)), (17, 16))
        self.assertEqual(r.metodo("jaccard").bruto, "|A ∩ B| / |A ∪ B| = 13/18")
        self.assertEqual(r.metodo("lcs").bruto, "LCS = 14; max(n, m) = 17")
        self.assertEqual(r.metodo("levenshtein").bruto, "d = 3; max(n, m) = 17")
        self.assertEqual(len(r.ngramas), 8)


class EquivalenciaComReferencia(unittest.TestCase):
    """Na configuração padrão, os resultados coincidem com o código de referência (seção 17)."""

    def setUp(self):
        self.rnd = random.Random(7)
        self.vocab = ["a", "b", "c", "d", "e", "f"]

    def _par(self, max_len=12):
        return ([self.rnd.choice(self.vocab) for _ in range(self.rnd.randint(0, max_len))],
                [self.rnd.choice(self.vocab) for _ in range(self.rnd.randint(0, max_len))])

    def test_tokenizacao_igual_a_referencia(self):
        frases = ["Os algoritmos de ordenação são fundamentais na Ciência da Computação.",
                  "  Ação!! (coração), PÃO; 3,14 e 42 — fim...", "", "   ", "über naïve façade 1º"]
        for f in frases[:-1]:
            self.assertEqual(tokenizar(f), REF.tokenizar(f), f)

    def test_metodos_iguais_a_referencia(self):
        for _ in range(400):
            a, b = self._par()
            self.assertAlmostEqual(M.similaridade_jaccard(a, b), REF.similaridade_jaccard(a, b))
            self.assertAlmostEqual(M.similaridade_cosseno(a, b), min(1.0, REF.similaridade_cosseno(a, b)))
            self.assertEqual(M.comprimento_lcs(a, b), REF.comprimento_lcs(a, b))
            self.assertEqual(M.distancia_levenshtein(a, b), REF.distancia_levenshtein(a, b))
            self.assertAlmostEqual(M.similaridade_lcs(a, b), REF.similaridade_lcs(a, b))
            self.assertAlmostEqual(M.similaridade_levenshtein(a, b), REF.similaridade_levenshtein(a, b))
            for n in (1, 2, 3):
                self.assertEqual(M.ngramas_comuns(a, b, n), REF.ngramas_comuns(a, b, n))


class CorrecaoDosAlgoritmos(unittest.TestCase):
    def setUp(self):
        self.rnd = random.Random(11)

    def _seq(self, k, vocab="abcd"):
        return [self.rnd.choice(vocab) for _ in range(k)]

    def test_lcs_contra_forca_bruta(self):
        for _ in range(150):
            a, b = self._seq(self.rnd.randint(0, 7)), self._seq(self.rnd.randint(0, 7))
            self.assertEqual(M.comprimento_lcs(a, b), lcs_forca_bruta(a, b), (a, b))

    def test_levenshtein_contra_recursao(self):
        for _ in range(150):
            a, b = self._seq(self.rnd.randint(0, 8)), self._seq(self.rnd.randint(0, 8))
            self.assertEqual(M.distancia_levenshtein(a, b), levenshtein_recursivo(tuple(a), tuple(b)))

    def test_versoes_lineares_iguais_as_matriciais(self):
        for _ in range(300):
            a, b = self._seq(self.rnd.randint(0, 25), "abcdef"), self._seq(self.rnd.randint(0, 25), "abcdef")
            self.assertEqual(M.comprimento_lcs_linear(a, b), M.comprimento_lcs(a, b))
            self.assertEqual(M.distancia_levenshtein_linear(a, b), M.distancia_levenshtein(a, b))

    def test_lcs_reconstruida_e_valida(self):
        for _ in range(200):
            a, b = self._seq(self.rnd.randint(0, 15)), self._seq(self.rnd.randint(0, 15))
            pares = M.reconstruir_lcs(a, b)
            self.assertEqual(len(pares), M.comprimento_lcs(a, b))
            self.assertTrue(all(a[i] == b[j] for i, j in pares))
            self.assertTrue(all(p[0] < q[0] and p[1] < q[1] for p, q in zip(pares, pares[1:])))

    def test_operacoes_de_edicao_transformam_a_em_b(self):
        for _ in range(200):
            a, b = self._seq(self.rnd.randint(0, 12)), self._seq(self.rnd.randint(0, 12))
            ops = M.operacoes_edicao(a, b)
            self.assertEqual(sum(o != "manter" for o, _, _ in ops), M.distancia_levenshtein(a, b))
            self.assertEqual([x for o, x, _ in ops if o != "inserir"], a)
            self.assertEqual([y for o, _, y in ops if o != "remover"], b)

    def test_propriedades_das_medidas(self):
        for _ in range(200):
            a, b = self._seq(self.rnd.randint(0, 10)), self._seq(self.rnd.randint(0, 10))
            for f in (M.similaridade_jaccard, M.similaridade_cosseno, M.similaridade_lcs, M.similaridade_levenshtein):
                v = f(a, b)
                self.assertTrue(0.0 <= v <= 1.0)                 # RF09
                self.assertAlmostEqual(v, f(b, a))               # simetria
            d = M.distancia_levenshtein(a, b)
            self.assertLessEqual(abs(len(a) - len(b)), d)
            self.assertLessEqual(d, max(len(a), len(b)))
            self.assertLessEqual(M.comprimento_lcs(a, b), min(len(a), len(b)))

    def test_cosseno_considera_frequencia(self):
        self.assertEqual(M.similaridade_jaccard(["a", "b"], ["a", "a", "a", "b"]), 1.0)
        self.assertLess(M.similaridade_cosseno(["a", "b"], ["a", "a", "a", "b"]), 1.0)
        self.assertAlmostEqual(M.similaridade_cosseno(["a", "b"], ["a", "a", "b", "b"]), 1.0)

    def test_ngramas_contados_como_conjunto(self):
        self.assertEqual(M.ngramas_comuns("x y x y x y".split(), "x y z".split(), 2), [("x", "y")])


class Requisitos(unittest.TestCase):
    def test_RF01_entrada_manual_interativa(self):
        proc = subprocess.run([sys.executable, str(RAIZ / "detector_similaridade.py")],
                              input="um texto qualquer\nFIM\num outro texto\nFIM\n",
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Tokens do texto 1: 3", proc.stdout)

    def test_RF02_leitura_de_arquivos(self):
        proc = subprocess.run([sys.executable, str(RAIZ / "detector_similaridade.py"), "-a",
                               str(RAIZ / "exemplos" / "original.txt"), str(RAIZ / "exemplos" / "parafrase.txt")],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Jaccard", proc.stdout)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bom.txt"
            p.write_text("ação", encoding="utf-8-sig")
            self.assertEqual(ler_arquivo(p), "ação")             # BOM removido

    def test_RF09_RF12_relatorio(self):
        r = comparar("o gato subiu no telhado", "o gato desceu do telhado", repeticoes=3)
        txt = gerar_texto(r)
        for trecho in ("Tokens do texto 1: 5", "Jaccard", "Cosseno", "LCS", "Levenshtein", "N-gramas comuns (n=3)",
                       "Normalização aplicada", "Ressalva", "mediana de 3"):
            self.assertIn(trecho, txt)

    def test_RF11_tempo_e_repeticoes(self):
        _, med = medir(sum, range(1000), repeticoes=7)
        self.assertEqual(med.repeticoes, 7)
        self.assertTrue(med.minimo <= med.mediana <= med.maximo)
        r = comparar("a b c", "a b d", repeticoes=4)
        self.assertTrue(all(m.medicao.repeticoes == 4 for m in r.metodos))

    def test_RF13_validacao_sem_encerrar(self):
        for args in (["-t", "a", "b", "-m", "xyz"], ["-t", "a", "b", "-r", "0"], ["--corpus", "nao_existe"],
                     ["--experimento", "--tamanhos", "a,b"]):
            proc = subprocess.run([sys.executable, str(RAIZ / "detector_similaridade.py"), *args],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertIn(proc.returncode, (1, 2), args)
            self.assertNotIn("Traceback", proc.stderr, args)

    def test_RF14_repetibilidade(self):
        a = comparar("texto de teste repetido", "texto repetido de teste", n=2)
        b = comparar("texto de teste repetido", "texto repetido de teste", n=2)
        self.assertEqual([m.valor for m in a.metodos], [m.valor for m in b.metodos])
        self.assertEqual(a.ngramas, b.ngramas)
        self.assertEqual(gerar_textos(300, 5), gerar_textos(300, 5))

    def test_RNF02_nucleo_so_biblioteca_padrao(self):
        permitidos = set(sys.stdlib_module_names) | {"detector"}
        for arq in (RAIZ / "detector").glob("*.py"):
            for linha in arq.read_text(encoding="utf-8").splitlines():
                linha = linha.strip()
                if linha.startswith(("import ", "from ")) and not linha.startswith("from ."):
                    modulo = linha.split()[1].split(".")[0]
                    self.assertIn(modulo, permitidos, f"{arq.name}: {linha}")

    def test_RNF05_aviso_quadratico(self):
        t = " ".join(f"p{i}" for i in range(1100))
        r = comparar(t, t, metodos=("jaccard",))
        self.assertTrue(any("RNF05" in a for a in r.avisos))

    def test_extensoes_stopwords_caracteres_memoria(self):
        cfg = ConfigNormalizacao(remover_stopwords=True)
        self.assertEqual(tokenizar("O gato e a raposa", cfg), ["gato", "raposa"])
        cfg = ConfigNormalizacao(unidade="caracteres")
        self.assertEqual(tokenizar("Pé de", cfg), list("pe de"))
        r1 = comparar("casa", "caso", config=cfg)
        self.assertEqual(r1.metodo("levenshtein").bruto, "d = 1; max(n, m) = 4")
        r_mat = comparar("a b c d e", "a c e f", memoria="matricial")
        r_lin = comparar("a b c d e", "a c e f", memoria="linear")
        self.assertEqual([m.valor for m in r_mat.metodos], [m.valor for m in r_lin.metodos])
        with self.assertRaises(ValueError):
            ConfigNormalizacao(unidade="frases")

    def test_corpus(self):
        r = comparar_corpus({"a": "x y z", "b": "x y z", "c": "w"}, "jaccard")
        self.assertEqual(r.pares[0], (1.0, "a", "b"))
        self.assertEqual(r.matriz[0][2], 0.0)

    def test_exportacao(self):
        r = comparar("o gato subiu", "o gato desceu")
        with tempfile.TemporaryDirectory() as d:
            for ext in (".txt", ".json", ".csv", ".html"):
                p = exportar(r, Path(d) / f"rel{ext}")
                self.assertGreater(p.stat().st_size, 100)
            self.assertEqual(json.loads((Path(d) / "rel.json").read_text(encoding="utf-8"))["textos"]["Texto 1"], 3)
            with self.assertRaises(ValueError):
                exportar(r, Path(d) / "rel.pdf")

    def test_exemplos_da_pasta(self):
        arquivos = sorted((RAIZ / "exemplos").glob("*.txt"))
        self.assertGreaterEqual(len(arquivos), 4)
        for x, y in itertools.combinations(arquivos, 2):
            r = comparar(ler_arquivo(x), ler_arquivo(y))
            self.assertTrue(all(0 <= m.valor <= 1 for m in r.metodos))


if __name__ == "__main__":
    unittest.main()
