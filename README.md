<div align="center">

# Detector de Similaridade entre Textos

**Compara dois textos com Jaccard, cosseno, LCS e Levenshtein e mede o custo de cada método**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-brightgreen)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

Quatro medidas de similaridade, n-gramas em comum e medição de tempo e memória, tudo implementado
do zero só com a biblioteca padrão do Python.

[Exemplo](#exemplo) · [Métodos](#métodos) · [Uso](#uso) · [Experimentos](#experimentos) · [Documentação](#documentação)

<img src="docs/img/gui_medidas.png" alt="Interface gráfica comparando dois textos: barras de 87,50% (Jaccard), 93,95% (cosseno), 91,18% (LCS) e 89,71% (Levenshtein)" width="900">

</div>

---

## Exemplo

```bash
python detector_similaridade.py --exemplo
```

```text
Tokens do texto 1: 17
Tokens do texto 2: 16

Método         Medida          Tempo   Medida bruta
------------------------------------------------------------------------
Jaccard        72.22%        17.6 µs   |A ∩ B| / |A ∪ B| = 13/18
Cosseno        86.52%        52.3 µs   A · B = 16; ‖A‖ = 4.3589; ‖B‖ = 4.2426
LCS            82.35%        55.8 µs   LCS = 14; max(n, m) = 17
Levenshtein    82.35%        94.2 µs   d = 3; max(n, m) = 17
------------------------------------------------------------------------

N-gramas comuns (n=3): 8   [distintos: 15 no texto 1, 14 no texto 2]
 - algoritmos de ordenacao
 - ciencia da computacao
 - de maneira eficiente
 ...
```

Além das medidas, o relatório mostra a maior subsequência comum e a lista mínima de edições
(inserções, remoções e substituições) que transforma um texto no outro.

## Métodos

Cada método olha para um aspecto diferente da semelhança. Considere `n` e `m` como a quantidade de tokens dos dois textos e `t` como o tamanho do n-grama (opção `-n`, padrão 3).

| Método | O que considera | Medida | Tempo | Memória |
|---|---|---|---|---|
| **Jaccard** | vocabulário compartilhado (conjuntos) | `\|A ∩ B\| / \|A ∪ B\|` | `O(n + m)` | `O(n + m)` |
| **Cosseno** | proporção entre as frequências das palavras | `A · B / (‖A‖ ‖B‖)` | `O(n + m)` | `O(n + m)` |
| **LCS** | ordem relativa das palavras, sem exigir vizinhança | `LCS / max(n, m)` | `O(n · m)` | `O(n · m)` ou `O(min(n, m))` |
| **Levenshtein** | esforço de edição em tokens | `1 − d / max(n, m)` | `O(n · m)` | `O(n · m)` ou `O(min(n, m))` |
| **n-gramas** | trechos idênticos de `t` palavras seguidas | lista dos n-gramas comuns | `O((n + m) · t)` | `O((n + m) · t)` |

LCS e Levenshtein usam programação dinâmica. Com `--memoria linear`, guardam só duas linhas da tabela,
o que reduz a memória de quadrática para linear sem mudar o resultado.

### Convenções

- Normalização padrão: minúsculas, remoção de acentos (NFD), pontuação vira espaço e espaços repetidos viram um só.
  Cada passo pode ser desligado (`--manter-acentos`, `--manter-maiusculas`, `--manter-pontuacao`).
- Dois textos vazios: Jaccard, LCS e Levenshtein dão 100%; o cosseno dá 0%, porque o vetor é nulo.
- Os n-gramas são comparados como conjuntos: repetições não contam.

> Um percentual de similaridade **não** prova plágio nem autoria. Use-o como apoio a uma revisão humana.

## Instalação

Requer **Python 3.10 ou superior**. Não há dependências externas.

```bash
git clone https://github.com/AlanyLourenco/detector-similaridade-textos.git
cd detector-similaridade-textos
```

## Uso

```bash
python detector_similaridade.py --exemplo                    # exemplo da especificação
python detector_similaridade.py                              # digitar os dois textos (cada um termina com FIM)
python detector_similaridade.py -t "texto um" "texto dois"
python detector_similaridade.py -a exemplos/original.txt exemplos/parafrase.txt
python detector_similaridade.py -a A.txt B.txt -n 4 -r 7 -o relatorio.html
python detector_similaridade.py -a A.txt B.txt -m jaccard,lcs --memoria linear
python detector_similaridade.py --corpus exemplos --metodo-corpus cosseno   # todos contra todos
python detector_similaridade.py --experimento                # experimento de desempenho (alguns minutos)
python detector_similaridade.py --gui                        # interface gráfica (tkinter)
python detector_similaridade.py -h                           # todas as opções
```

| Opção | Efeito |
|---|---|
| `-n N` | tamanho dos n-gramas (padrão 3) |
| `-m jaccard,cosseno,…` | escolhe os métodos |
| `-r R` | repete cada método `R` vezes e mostra a mediana do tempo |
| `--memoria linear` | LCS e Levenshtein com duas linhas em vez da matriz completa |
| `--stopwords` | ignora palavras muito frequentes |
| `--caracteres` | compara caracteres em vez de palavras |
| `-o arquivo` | exporta o relatório em `.txt`, `.json`, `.csv` ou `.html` |

Códigos de saída: `0` sucesso, `1` erro de entrada (arquivo), `2` parâmetro inválido.

### Textos de exemplo

A pasta [`exemplos/`](exemplos) tem um texto `original.txt` e variações dele: uma cópia com pequenos ajustes,
uma paráfrase, uma versão com as frases reordenadas, um texto de outro tema e um arquivo vazio. Comparar o
original com cada um mostra como os métodos reagem a cada tipo de mudança.

<p align="center">
  <img src="docs/img/gui_lcs.png" alt="Aba da interface que destaca a maior subsequência comum nos dois textos" width="800">
</p>

## Experimentos

O comando `--experimento` compara textos de 100 a 5.000 tokens, repete cada medição e salva os resultados em
[`docs/experimentos/`](docs/experimentos).

**Tempo (mediana, escala log)**

<img src="docs/experimentos/grafico_tempo.svg" alt="Gráfico de tempo por tamanho do texto, em escala logarítmica" width="820">

**Memória (pico, escala log)**

<img src="docs/experimentos/grafico_memoria.svg" alt="Gráfico de memória por tamanho do texto, em escala logarítmica" width="820">

O que os números mostram:

- **Jaccard e cosseno crescem de forma linear.** Com 5.000 tokens, levam cerca de 1 ms e 2,6 ms.
- **LCS e Levenshtein crescem de forma quadrática.** Com 5.000 tokens, levam cerca de 18 s e 42 s.
- **A versão com duas linhas mantém o tempo e derruba a memória.** Com 2.000 tokens, o Levenshtein cai de
  cerca de 135 MB (matriz completa) para cerca de 144 KB.

## Estrutura do projeto

```text
detector_similaridade.py      ponto de entrada
detector/
├── preprocessamento.py       normalização configurável e tokenização
├── metodos.py                Jaccard, cosseno, LCS, Levenshtein e n-gramas
├── medicao.py                tempo (perf_counter), repetições, mediana e ambiente
├── analise.py                orquestração: comparar() → ResultadoComparacao
├── relatorio.py              relatórios em texto, JSON, CSV e HTML
├── entrada.py                leitura de .txt em UTF-8 com mensagens de erro claras
├── corpus.py                 comparação de todos contra todos
├── experimentos.py           experimento de desempenho e gráficos SVG
└── cli.py · gui.py           linha de comando e interface gráfica
testes/                       plano de testes, código de referência e oráculos
exemplos/                     textos de exemplo
docs/                         documentação em PDF e resultados dos experimentos
```

## Testes

```bash
python -m unittest discover -s testes -v
```

São 36 testes: o plano de testes da especificação, a equivalência com um código de referência e
oráculos para os casos-limite.

## Documentação

A documentação completa, com requisitos, diagramas UML, fluxogramas, análise de complexidade e experimentos,
está em [`docs/Documentacao_Detector_Similaridade.pdf`](docs/Documentacao_Detector_Similaridade.pdf).

## Contexto

Projeto desenvolvido para a disciplina **Análise e Projeto de Algoritmos** (INF0409) do Instituto de Informática
da Universidade Federal de Goiás (UFG), em 2026/2.

## Licença

Distribuído sob a licença MIT. Veja [`LICENSE`](LICENSE).
