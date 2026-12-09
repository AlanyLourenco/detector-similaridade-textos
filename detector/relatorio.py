"""Relatórios (RF12) em texto, JSON, CSV e HTML."""
from __future__ import annotations

import csv
import html
import io
import json
from pathlib import Path

from .analise import ResultadoComparacao
from .medicao import formatar_tempo

LARGURA = 72
RESSALVA = ("Cada medida captura um aspecto diferente da similaridade e os percentuais não são a mesma "
            "grandeza. Um percentual alto não prova plágio nem autoria: textos do mesmo tema compartilham "
            "vocabulário, e paráfrases podem ter similaridade lexical baixa. Use o resultado como apoio à "
            "revisão humana.")

NOMES_OPERACAO = {"manter": "=", "substituir": "~", "remover": "-", "inserir": "+"}


def _quebrar(texto: str, recuo: str = "  ", largura: int = LARGURA) -> list[str]:
    linhas, atual = [], recuo
    for palavra in texto.split():
        if len(atual) + len(palavra) + 1 > largura and atual.strip():
            linhas.append(atual.rstrip())
            atual = recuo
        atual += palavra + " "
    if atual.strip():
        linhas.append(atual.rstrip())
    return linhas


def _plural(k: int, um: str, varios: str) -> str:
    return f"{k} {um if k == 1 else varios}"


def _contagem_edicoes(r: ResultadoComparacao) -> dict[str, int]:
    cont = {"manter": 0, "substituir": 0, "remover": 0, "inserir": 0}
    for op, _, _ in r.edicoes or []:
        cont[op] += 1
    return cont


def gerar_texto(r: ResultadoComparacao, max_ngramas: int = 10, detalhes: bool = True) -> str:
    """Relatório para o terminal, no formato do código de referência, com as informações adicionais."""
    L = ["=" * LARGURA, "DETECTOR DE SIMILARIDADE ENTRE TEXTOS".center(LARGURA), "=" * LARGURA]
    for rot, toks in ((r.rotulo1, r.tokens1), (r.rotulo2, r.tokens2)):
        L.append(f"Tokens do {rot.lower()}: {len(toks)}" if rot.startswith("Texto")
                 else f"Tokens em {rot}: {len(toks)}")
    L.append("")
    L.append("Normalização aplicada:")
    L += [f"  - {d}" for d in r.config.descricao()]
    L.append(f"Parâmetros: n = {r.n} | memória de LCS/Levenshtein: {r.memoria} | repetições: {r.repeticoes}")
    L.append("")
    L.append(f"{'Método':<12} {'Medida':>8}   {'Tempo':>12}   Medida bruta")
    L.append("-" * LARGURA)
    for m in r.metodos:
        L.append(f"{m.descricao.nome:<12} {m.percentual:7.2f}%   {formatar_tempo(m.medicao.mediana):>12}   {m.bruto}")
    L.append("-" * LARGURA)
    L.append(f"Pré-processamento (normalização + tokenização): {formatar_tempo(r.tempo_preprocessamento.mediana)}")
    L.append(f"n-gramas comuns: {formatar_tempo(r.tempo_ngramas.mediana)}")
    if r.repeticoes > 1:
        L.append(f"(tempos = mediana de {r.repeticoes} execuções com time.perf_counter)")
    L.append("")

    total = len(r.ngramas)
    L.append(f"N-gramas comuns (n={r.n}): {total}"
             f"   [distintos: {r.ngramas_distintos[0]} no texto 1, {r.ngramas_distintos[1]} no texto 2]")
    for g in r.ngramas[:max_ngramas]:
        L.append(" - " + " ".join(g))
    if total > max_ngramas:
        L.append(f" ... e mais {total - max_ngramas}")

    if detalhes and r.lcs_pares is not None:
        L.append("")
        L.append(f"Uma maior subsequência comum ({_plural(len(r.lcs_pares), 'token', 'tokens')}):")
        L += _quebrar(" ".join(r.lcs_tokens) or "(vazia)")
        c = _contagem_edicoes(r)
        dist = c["substituir"] + c["remover"] + c["inserir"]
        L.append("")
        L += _quebrar(f"Edições mínimas do texto 1 para o texto 2 (d = {dist}): "
                      f"{_plural(c['substituir'], 'substituição', 'substituições')}, "
                      f"{_plural(c['remover'], 'remoção', 'remoções')}, "
                      f"{_plural(c['inserir'], 'inserção', 'inserções')}; "
                      f"{_plural(c['manter'], 'token mantido', 'tokens mantidos')}.", recuo="")
        mostradas = [(o, x, y) for o, x, y in r.edicoes if o != "manter"][:12]
        for o, x, y in mostradas:
            if o == "substituir":
                L.append(f"  ~ '{x}' → '{y}'")
            elif o == "remover":
                L.append(f"  - remover '{x}'")
            else:
                L.append(f"  + inserir '{y}'")
        if dist > len(mostradas):
            L.append(f"  ... e mais {dist - len(mostradas)}")

    L.append("")
    L.append("O que cada medida considera:")
    for m in r.metodos:
        d = m.descricao
        L += _quebrar(f"{d.nome} = {d.formula}. Considera {d.aspecto}; ignora {d.ignora}. "
                      f"Custo: {d.tempo} de tempo, {d.espaco} de espaço.", recuo="  ")
    if r.avisos:
        L.append("")
        L.append("Avisos:")
        for a in r.avisos:
            L += _quebrar("! " + a, recuo="  ")
    L.append("")
    L += _quebrar("Ressalva: " + RESSALVA, recuo="")
    L.append("=" * LARGURA)
    return "\n".join(L)


def gerar_json(r: ResultadoComparacao) -> str:
    return json.dumps(r.como_dict(), ensure_ascii=False, indent=2)


def gerar_csv(r: ResultadoComparacao) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["metodo", "percentual", "medida_bruta", "formula", "tempo_mediana_s", "repeticoes",
                "tokens_texto1", "tokens_texto2", "n"])
    for m in r.metodos:
        w.writerow([m.descricao.nome, f"{m.percentual:.4f}".replace(".", ","), m.bruto, m.descricao.formula,
                    f"{m.medicao.mediana:.9f}".replace(".", ","), m.medicao.repeticoes,
                    len(r.tokens1), len(r.tokens2), r.n])
    return buf.getvalue()


def _realce(tokens: list[str], indices: set[int]) -> str:
    return " ".join(f"<mark>{html.escape(t)}</mark>" if i in indices else html.escape(t)
                    for i, t in enumerate(tokens))


def gerar_html(r: ResultadoComparacao, max_ngramas: int = 50) -> str:
    e = html.escape
    linhas = "".join(
        f"<tr><td>{e(m.descricao.nome)}</td><td class='num'><b>{m.percentual:.2f}%</b>"
        f"<div class='barra'><span style='width:{m.percentual:.1f}%'></span></div></td>"
        f"<td>{e(m.bruto)}</td><td>{e(m.descricao.formula)}</td><td>{e(m.descricao.aspecto)}</td>"
        f"<td class='num'>{e(formatar_tempo(m.medicao.mediana))}</td></tr>" for m in r.metodos)
    ngr = "".join(f"<li>{e(' '.join(g))}</li>" for g in r.ngramas[:max_ngramas])
    if len(r.ngramas) > max_ngramas:
        ngr += f"<li>… e mais {len(r.ngramas) - max_ngramas}</li>"
    lcs_html = ""
    if r.lcs_pares is not None:
        i1 = {i for i, _ in r.lcs_pares}
        i2 = {j for _, j in r.lcs_pares}
        lcs_html = (f"<h2>Maior subsequência comum ({len(r.lcs_pares)} tokens)</h2>"
                    f"<p class='leg'>Tokens da LCS destacados nos dois textos normalizados.</p>"
                    f"<div class='lado'><div><h3>{e(r.rotulo1)}</h3><p class='tok'>{_realce(r.tokens1, i1)}</p></div>"
                    f"<div><h3>{e(r.rotulo2)}</h3><p class='tok'>{_realce(r.tokens2, i2)}</p></div></div>")
        ops = "".join(
            f"<span class='op {o}' title='{o}'>{e(x) if o != 'inserir' else ''}"
            f"{' → ' if o == 'substituir' else ''}{e(y) if o in ('inserir', 'substituir') else ''}</span> "
            for o, x, y in r.edicoes)
        c = _contagem_edicoes(r)
        lcs_html += (f"<h2>Edições de Levenshtein</h2><p class='leg'>{c['manter']} mantidos · "
                     f"{c['substituir']} substituições · {c['remover']} remoções · {c['inserir']} inserções</p>"
                     f"<p class='tok'>{ops}</p>")
    avisos = "".join(f"<li>{e(a)}</li>" for a in r.avisos)
    amb = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in r.ambiente.items() if k != "executavel")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Similaridade entre textos</title><style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1d2733}}
table{{border-collapse:collapse;width:100%;margin:8px 0 16px}}th,td{{border:1px solid #cfd6de;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#eef3f8}}.num{{text-align:right;white-space:nowrap}}.barra{{height:6px;background:#e6eaef;border-radius:3px;margin-top:4px}}
.barra span{{display:block;height:6px;background:#1f5f8b;border-radius:3px}}.leg{{color:#5b6878;font-size:14px}}
.lado{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}.tok{{line-height:1.9;font-size:14px}}
mark{{background:#ffe08a;padding:1px 2px;border-radius:3px}}.op{{padding:1px 4px;border-radius:3px;font-size:13px}}
.op.substituir{{background:#fde2c0}}.op.remover{{background:#f8d0d0;text-decoration:line-through}}.op.inserir{{background:#cfeed8}}
.nota{{background:#f4f6f9;border-left:4px solid #1f5f8b;padding:8px 12px}}</style></head><body>
<h1>Detector de similaridade entre textos</h1>
<p>{e(r.rotulo1)}: <b>{len(r.tokens1)}</b> tokens · {e(r.rotulo2)}: <b>{len(r.tokens2)}</b> tokens ·
n = {r.n} · memória: {e(r.memoria)} · repetições: {r.repeticoes}</p>
<table><tr><th>Método</th><th>Medida</th><th>Medida bruta</th><th>Fórmula</th><th>Considera</th><th>Tempo</th></tr>{linhas}</table>
<h2>N-gramas comuns (n = {r.n}): {len(r.ngramas)}</h2><ul>{ngr or '<li>nenhum</li>'}</ul>
{lcs_html}
<h2>Normalização</h2><ul>{''.join(f'<li>{e(d)}</li>' for d in r.config.descricao())}</ul>
{f'<h2>Avisos</h2><ul>{avisos}</ul>' if avisos else ''}
<h2>Ambiente</h2><table>{amb}</table>
<p class="nota">{e(RESSALVA)}</p></body></html>"""


def exportar(r: ResultadoComparacao, caminho) -> Path:
    """Grava o relatório no formato indicado pela extensão: .txt, .json, .csv ou .html."""
    p = Path(caminho)
    geradores = {".txt": gerar_texto, ".json": gerar_json, ".csv": gerar_csv, ".html": gerar_html,
                 ".htm": gerar_html}
    ext = p.suffix.lower()
    if ext not in geradores:
        raise ValueError(f"formato não suportado: '{ext or p.name}'. Use .txt, .json, .csv ou .html.")
    p.write_text(geradores[ext](r), encoding="utf-8-sig" if ext == ".csv" else "utf-8")
    return p
