"""Interface gráfica em tkinter (extensão da seção 14). Usa apenas a biblioteca padrão."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .analise import DESCRICOES, ORDEM_METODOS, comparar
from .cli import EXEMPLO_1, EXEMPLO_2
from .entrada import ErroEntrada, ler_arquivo
from .medicao import formatar_tempo
from .preprocessamento import ConfigNormalizacao
from .relatorio import exportar, gerar_texto

FONTE = ("Segoe UI", 10)
MONO = ("Consolas", 10)


class AplicacaoGUI(ttk.Frame):
    def __init__(self, mestre: tk.Tk):
        super().__init__(mestre, padding=8)
        self.mestre = mestre
        self.resultado = None
        mestre.title("Detector de Similaridade entre Textos")
        mestre.geometry("1200x650")
        mestre.minsize(980, 600)
        self.pack(fill="both", expand=True)
        self._montar()

    # ------------------------------------------------------------------ montagem
    def _montar(self):
        topo = ttk.Frame(self)
        topo.pack(fill="both", expand=True)
        self.editores = []
        self.rotulos = ["Texto 1", "Texto 2"]
        for k in range(2):
            col = ttk.LabelFrame(topo, text=f"Texto {k + 1}", padding=4)
            col.pack(side="left", fill="both", expand=True, padx=(0 if k == 0 else 6, 0))
            barra = ttk.Frame(col)
            barra.pack(fill="x")
            ttk.Button(barra, text="Abrir .txt…", command=lambda i=k: self._abrir(i)).pack(side="left")
            ttk.Button(barra, text="Limpar", command=lambda i=k: self._limpar(i)).pack(side="left", padx=4)
            info = ttk.Label(barra, text="", foreground="#555")
            info.pack(side="right")
            txt = tk.Text(col, wrap="word", height=7, font=FONTE, undo=True)
            sb = ttk.Scrollbar(col, command=txt.yview)
            txt.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
            txt.pack(fill="both", expand=True)
            self.editores.append((txt, info, col))

        opc = ttk.LabelFrame(self, text="Opções", padding=6)
        opc.pack(fill="x", pady=6)
        self.v_min = tk.BooleanVar(value=True)
        self.v_ace = tk.BooleanVar(value=True)
        self.v_pon = tk.BooleanVar(value=True)
        self.v_stop = tk.BooleanVar(value=False)
        for texto, var in (("minúsculas", self.v_min), ("remover acentos", self.v_ace),
                           ("remover pontuação", self.v_pon), ("ignorar stopwords", self.v_stop)):
            ttk.Checkbutton(opc, text=texto, variable=var).pack(side="left", padx=4)
        ttk.Separator(opc, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Label(opc, text="unidade").pack(side="left")
        self.v_uni = tk.StringVar(value="palavras")
        ttk.Combobox(opc, textvariable=self.v_uni, values=("palavras", "caracteres"), width=10,
                     state="readonly").pack(side="left", padx=4)
        ttk.Label(opc, text="n").pack(side="left", padx=(8, 0))
        self.v_n = tk.StringVar(value="3")
        ttk.Spinbox(opc, from_=1, to=20, textvariable=self.v_n, width=4).pack(side="left", padx=4)
        ttk.Label(opc, text="repetições").pack(side="left", padx=(8, 0))
        self.v_rep = tk.StringVar(value="5")
        ttk.Spinbox(opc, from_=1, to=100, textvariable=self.v_rep, width=4).pack(side="left", padx=4)
        ttk.Label(opc, text="memória").pack(side="left", padx=(8, 0))
        self.v_mem = tk.StringVar(value="matricial")
        ttk.Combobox(opc, textvariable=self.v_mem, values=("matricial", "linear"), width=9,
                     state="readonly").pack(side="left", padx=4)

        acoes = ttk.Frame(self)
        acoes.pack(fill="x")
        ttk.Button(acoes, text="COMPARAR", command=self.comparar).pack(side="left", ipadx=18)
        ttk.Button(acoes, text="Exemplo da especificação", command=self._exemplo).pack(side="left", padx=6)
        ttk.Button(acoes, text="Exportar relatório…", command=self._exportar).pack(side="left")
        ttk.Separator(acoes, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Label(acoes, text="métodos:").pack(side="left")
        self.v_met = {m: tk.BooleanVar(value=True) for m in ORDEM_METODOS}
        for m in ORDEM_METODOS:
            ttk.Checkbutton(acoes, text=DESCRICOES[m].nome, variable=self.v_met[m]).pack(side="left", padx=2)
        self.status = ttk.Label(acoes, text="Informe os dois textos e clique em COMPARAR.", foreground="#555")
        self.status.pack(side="left", padx=12)

        abas = ttk.Notebook(self)
        abas.pack(fill="both", expand=True, pady=(6, 0))
        self.abas = abas
        # medidas
        f1 = ttk.Frame(abas, padding=4)
        abas.add(f1, text="Medidas")
        cols = ("medida", "bruto", "tempo", "considera")
        self.tabela = ttk.Treeview(f1, columns=cols, show="tree headings", height=5)
        self.tabela.heading("#0", text="Método")
        self.tabela.column("#0", width=120)
        for c, t, w in (("medida", "Medida", 90), ("bruto", "Medida bruta", 300),
                        ("tempo", "Tempo (mediana)", 120), ("considera", "Considera", 480)):
            self.tabela.heading(c, text=t)
            self.tabela.column(c, width=w, anchor="e" if c in ("medida", "tempo") else "w")
        self.tabela.pack(fill="x")
        self.barras = tk.Canvas(f1, height=140, bg="white", highlightthickness=0)
        self.barras.pack(fill="both", expand=True, pady=6)
        # n-gramas
        f2 = ttk.Frame(abas, padding=4)
        abas.add(f2, text="N-gramas comuns")
        self.lista_ng = tk.Listbox(f2, font=MONO)
        self.lista_ng.pack(fill="both", expand=True)
        # LCS
        f3 = ttk.Frame(abas, padding=4)
        abas.add(f3, text="LCS destacada")
        self.lcs_txt = []
        for k in range(2):
            t = tk.Text(f3, wrap="word", height=6, font=FONTE)
            t.tag_configure("lcs", background="#ffe08a")
            t.pack(side="left", fill="both", expand=True, padx=(0 if k == 0 else 6, 0))
            self.lcs_txt.append(t)
        # edições
        f4 = ttk.Frame(abas, padding=4)
        abas.add(f4, text="Edições (Levenshtein)")
        self.ed_txt = tk.Text(f4, wrap="word", font=FONTE)
        for tag, cor in (("substituir", "#fde2c0"), ("remover", "#f8d0d0"), ("inserir", "#cfeed8")):
            self.ed_txt.tag_configure(tag, background=cor)
        self.ed_txt.tag_configure("remover", overstrike=True)
        self.ed_txt.pack(fill="both", expand=True)
        # relatório
        f5 = ttk.Frame(abas, padding=4)
        abas.add(f5, text="Relatório completo")
        self.rel = tk.Text(f5, wrap="none", font=MONO)
        sb = ttk.Scrollbar(f5, command=self.rel.yview)
        self.rel.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.rel.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ ações
    def _abrir(self, k):
        caminho = filedialog.askopenfilename(title=f"Abrir texto {k + 1}",
                                             filetypes=[("Texto UTF-8", "*.txt"), ("Todos", "*.*")])
        if not caminho:
            return
        try:
            conteudo = ler_arquivo(caminho)
        except ErroEntrada as exc:
            messagebox.showerror("Erro de leitura", str(exc))
            return
        txt, info, col = self.editores[k]
        txt.delete("1.0", "end")
        txt.insert("1.0", conteudo)
        self.rotulos[k] = caminho.replace("\\", "/").split("/")[-1]
        col.configure(text=f"Texto {k + 1} — {self.rotulos[k]}")
        info.configure(text=f"{len(conteudo)} caracteres")

    def _limpar(self, k):
        txt, info, col = self.editores[k]
        txt.delete("1.0", "end")
        info.configure(text="")
        self.rotulos[k] = f"Texto {k + 1}"
        col.configure(text=f"Texto {k + 1}")

    def _exemplo(self):
        for k, t in enumerate((EXEMPLO_1, EXEMPLO_2)):
            self._limpar(k)
            self.editores[k][0].insert("1.0", t)
        self.comparar()

    def _inteiro(self, var, nome):
        try:
            v = int(var.get())
        except ValueError:
            raise ValueError(f"{nome} deve ser um número inteiro positivo.")
        if v <= 0:
            raise ValueError(f"{nome} deve ser um número inteiro positivo.")
        return v

    def comparar(self):
        textos = [ed[0].get("1.0", "end-1c") for ed in self.editores]
        try:
            n = self._inteiro(self.v_n, "n")
            rep = self._inteiro(self.v_rep, "O número de repetições")
            metodos = tuple(m for m in ORDEM_METODOS if self.v_met[m].get())
            if not metodos:
                raise ValueError("Selecione pelo menos um método.")
            cfg = ConfigNormalizacao(self.v_min.get(), self.v_ace.get(), self.v_pon.get(), self.v_stop.get(),
                                     self.v_uni.get())
            self.status.configure(text="Calculando…")
            self.update_idletasks()
            r = comparar(textos[0], textos[1], config=cfg, n=n, metodos=metodos, repeticoes=rep,
                         memoria=self.v_mem.get(), rotulos=tuple(self.rotulos))
        except ValueError as exc:
            messagebox.showwarning("Parâmetro inválido", str(exc))
            self.status.configure(text=str(exc))
            return
        self.resultado = r
        self._mostrar(r)

    def _mostrar(self, r):
        self.status.configure(text=f"{len(r.tokens1)} e {len(r.tokens2)} tokens · {len(r.ngramas)} {r.n}-gramas "
                                   f"comuns" + (f" · {len(r.avisos)} aviso(s)" if r.avisos else ""))
        for i in self.tabela.get_children():
            self.tabela.delete(i)
        for m in r.metodos:
            self.tabela.insert("", "end", text=m.descricao.nome,
                               values=(f"{m.percentual:.2f}%", m.bruto, formatar_tempo(m.medicao.mediana),
                                       m.descricao.aspecto))
        self._desenhar_barras(r)
        self.lista_ng.delete(0, "end")
        for g in r.ngramas:
            self.lista_ng.insert("end", " ".join(g))
        if not r.ngramas:
            self.lista_ng.insert("end", f"(nenhum {r.n}-grama em comum)")
        for k, (toks, idx) in enumerate(((r.tokens1, {i for i, _ in r.lcs_pares or []}),
                                         (r.tokens2, {j for _, j in r.lcs_pares or []}))):
            t = self.lcs_txt[k]
            t.delete("1.0", "end")
            sep = "" if r.config.unidade == "caracteres" else " "
            for i, tok in enumerate(toks):
                t.insert("end", tok, ("lcs",) if i in idx else ())
                t.insert("end", sep)
        self.ed_txt.delete("1.0", "end")
        if r.edicoes is None:
            self.ed_txt.insert("end", "Edições não calculadas (entrada grande).")
        else:
            for op, x, y in r.edicoes:
                rot = {"manter": x, "substituir": f"{x} → {y}", "remover": x, "inserir": y}[op]
                self.ed_txt.insert("end", rot, (op,) if op != "manter" else ())
                self.ed_txt.insert("end", " ")
        self.rel.delete("1.0", "end")
        self.rel.insert("1.0", gerar_texto(r, max_ngramas=50))

    def _desenhar_barras(self, r):
        c = self.barras
        c.delete("all")
        c.update_idletasks()
        w = max(c.winfo_width(), 600)
        x0, x1 = 120, w - 80
        for k, m in enumerate(r.metodos):
            y = 14 + k * 32
            c.create_text(x0 - 10, y + 10, text=m.descricao.nome, anchor="e", font=FONTE)
            c.create_rectangle(x0, y, x1, y + 20, fill="#eef1f5", outline="")
            c.create_rectangle(x0, y, x0 + (x1 - x0) * m.valor, y + 20, fill="#1f5f8b", outline="")
            c.create_text(x1 + 8, y + 10, text=f"{m.percentual:.2f}%", anchor="w", font=FONTE)

    def _exportar(self):
        if not self.resultado:
            messagebox.showinfo("Exportar", "Faça uma comparação primeiro.")
            return
        caminho = filedialog.asksaveasfilename(
            title="Exportar relatório", defaultextension=".html",
            filetypes=[("HTML", "*.html"), ("Texto", "*.txt"), ("JSON", "*.json"), ("CSV", "*.csv")])
        if caminho:
            try:
                exportar(self.resultado, caminho)
                self.status.configure(text=f"Relatório gravado em {caminho}")
            except (ValueError, OSError) as exc:
                messagebox.showerror("Exportar", str(exc))


def iniciar_gui():
    raiz = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    AplicacaoGUI(raiz)
    raiz.mainloop()
