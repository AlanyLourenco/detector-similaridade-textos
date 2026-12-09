"""Interface de linha de comando (RF01, RF02, RF13, RF14).

Códigos de saída: 0 = sucesso; 1 = erro de entrada (arquivo, texto); 2 = parâmetro inválido.
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .analise import ORDEM_METODOS, comparar
from .entrada import ErroEntrada, ler_arquivo
from .preprocessamento import ConfigNormalizacao
from .relatorio import exportar, gerar_texto

EXEMPLO_1 = """Os algoritmos de ordenação são fundamentais na Ciência da Computação.
Eles permitem resolver problemas de maneira eficiente."""
EXEMPLO_2 = """Algoritmos de ordenação são importantes na Ciência da Computação.
Eles permitem solucionar problemas de maneira eficiente."""


def _inteiro_positivo(nome):
    def conv(v):
        try:
            x = int(v)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{nome} deve ser um número inteiro positivo (recebido: '{v}').")
        if x <= 0:
            raise argparse.ArgumentTypeError(f"{nome} deve ser um número inteiro positivo (recebido: {x}).")
        return x
    return conv


def _metodos(v: str):
    escolhidos = tuple(m.strip().lower() for m in v.split(",") if m.strip())
    invalidos = [m for m in escolhidos if m not in ORDEM_METODOS]
    if invalidos or not escolhidos:
        raise argparse.ArgumentTypeError(f"métodos inválidos: {', '.join(invalidos) or v}. "
                                         f"Use uma lista separada por vírgulas de: {', '.join(ORDEM_METODOS)}.")
    return escolhidos


def criar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="detector_similaridade.py",
        description="Detector de Similaridade entre Textos: Jaccard, cosseno, LCS, Levenshtein e n-gramas.",
        epilog="Sem -a, -t, --exemplo, --corpus ou --experimento, os dois textos são pedidos no terminal.")
    ent = p.add_argument_group("entrada (RF01, RF02)")
    ent.add_argument("-a", "--arquivos", nargs=2, metavar=("ARQ1", "ARQ2"), help="dois arquivos .txt em UTF-8")
    ent.add_argument("-t", "--textos", nargs=2, metavar=("TEXTO1", "TEXTO2"), help="dois textos na própria linha")
    ent.add_argument("--exemplo", action="store_true", help="usa o exemplo da seção 17 da especificação")
    norm = p.add_argument_group("normalização (RF03, RF04)")
    norm.add_argument("--manter-acentos", action="store_true", help="não remove acentos")
    norm.add_argument("--manter-maiusculas", action="store_true", help="não converte para minúsculas")
    norm.add_argument("--manter-pontuacao", action="store_true", help="mantém sinais como tokens próprios")
    norm.add_argument("--stopwords", action="store_true", help="ignora palavras muito frequentes (extensão)")
    norm.add_argument("--caracteres", action="store_true", help="compara caracteres em vez de palavras (extensão)")
    met = p.add_argument_group("métodos e medição")
    met.add_argument("-n", "--ngrama", type=_inteiro_positivo("n"), default=3, help="tamanho dos n-gramas (padrão 3)")
    met.add_argument("-m", "--metodos", type=_metodos, default=ORDEM_METODOS,
                     help="métodos separados por vírgula (padrão: todos)")
    met.add_argument("-r", "--repeticoes", type=_inteiro_positivo("repetições"), default=1,
                     help="execuções por método; o tempo exibido é a mediana (RF11, RF14)")
    met.add_argument("--memoria", choices=("matricial", "linear"), default="matricial",
                     help="LCS/Levenshtein com matriz completa ou com duas linhas")
    met.add_argument("--sem-detalhes", action="store_true", help="não reconstrói a LCS nem as edições")
    sai = p.add_argument_group("saída (RF12)")
    sai.add_argument("--max-ngramas", type=_inteiro_positivo("max-ngramas"), default=10)
    sai.add_argument("-o", "--exportar", action="append", default=[], metavar="ARQUIVO",
                     help="grava o relatório (.txt, .json, .csv, .html); pode repetir")
    ext = p.add_argument_group("extensões")
    ext.add_argument("--corpus", metavar="PASTA", help="compara todos os .txt de uma pasta entre si")
    ext.add_argument("--metodo-corpus", choices=ORDEM_METODOS, default="jaccard")
    ext.add_argument("--experimento", action="store_true", help="executa o experimento de desempenho (seção 13)")
    ext.add_argument("--tamanhos", default="100,500,1000,2000,5000", help="tamanhos do experimento")
    ext.add_argument("--saida", default="resultados_experimento", help="pasta dos resultados do experimento")
    ext.add_argument("--gui", action="store_true", help="abre a interface gráfica")
    p.add_argument("--versao", action="version", version=f"%(prog)s {__version__}")
    return p


def _ler_interativo(rotulo: str) -> str:
    print(f"Digite o {rotulo} (termine com uma linha contendo apenas FIM):")
    linhas = []
    while True:
        try:
            linha = input()
        except EOFError:
            break
        if linha.strip() == "FIM":
            break
        linhas.append(linha)
    return "\n".join(linhas)


def _config(args) -> ConfigNormalizacao:
    return ConfigNormalizacao(minusculas=not args.manter_maiusculas, remover_acentos=not args.manter_acentos,
                              remover_pontuacao=not args.manter_pontuacao, remover_stopwords=args.stopwords,
                              unidade="caracteres" if args.caracteres else "palavras")


def _executar_experimento(args) -> int:
    from .experimentos import executar, salvar, tabela_texto
    try:
        tamanhos = [int(t) for t in args.tamanhos.split(",") if t.strip()]
        if not tamanhos or min(tamanhos) <= 0:
            raise ValueError
    except ValueError:
        print(f"Erro: --tamanhos deve ser uma lista de inteiros positivos (recebido: '{args.tamanhos}').",
              file=sys.stderr)
        return 2
    print("Experimento de desempenho — pode levar alguns minutos para tamanhos grandes.")
    linhas = executar(tamanhos, repeticoes=max(args.repeticoes, 5) if args.repeticoes == 1 else args.repeticoes,
                      progresso=lambda s: print("  " + s, flush=True))
    caminhos = salvar(linhas, args.saida)
    print()
    print(tabela_texto(linhas))
    print()
    for k, c in caminhos.items():
        print(f"{k:>8}: {c}")
    return 0


def executar(argv=None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = criar_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from .gui import iniciar_gui
        iniciar_gui()
        return 0
    if args.experimento:
        return _executar_experimento(args)

    try:
        config = _config(args)
        if args.corpus:
            from .corpus import carregar_pasta, comparar_corpus, gerar_texto_corpus
            textos, erros = carregar_pasta(args.corpus)
            if len(textos) < 2:
                print(f"Erro: a pasta precisa de pelo menos dois arquivos .txt legíveis "
                      f"(encontrados: {len(textos)}).", file=sys.stderr)
                for e in erros:
                    print("  " + e, file=sys.stderr)
                return 1
            r = comparar_corpus(textos, args.metodo_corpus, config)
            r.erros = erros
            print(gerar_texto_corpus(r))
            return 0

        if args.arquivos:
            t1, t2 = (ler_arquivo(c) for c in args.arquivos)
            rotulos = tuple(args.arquivos)
        elif args.textos:
            t1, t2 = args.textos
            rotulos = ("Texto 1", "Texto 2")
        elif args.exemplo:
            t1, t2 = EXEMPLO_1, EXEMPLO_2
            rotulos = ("Texto 1", "Texto 2")
        else:
            t1 = _ler_interativo("texto 1")
            t2 = _ler_interativo("texto 2")
            rotulos = ("Texto 1", "Texto 2")

        r = comparar(t1, t2, config=config, n=args.ngrama, metodos=args.metodos, repeticoes=args.repeticoes,
                     memoria=args.memoria, detalhar=False if args.sem_detalhes else None, rotulos=rotulos)
        print(gerar_texto(r, max_ngramas=args.max_ngramas))
        for destino in args.exportar:
            print(f"Relatório gravado em: {exportar(r, destino)}")
        return 0
    except ErroEntrada as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário.", file=sys.stderr)
        return 130


def main(argv=None) -> None:
    sys.exit(executar(argv))
