"""Medição de tempo (RF11) e registro do ambiente (RNF06).

O tempo é medido com time.perf_counter(), o relógio monotônico de maior resolução
disponível. Para reduzir ruído, cada método pode ser executado várias vezes; a coleta de
lixo é feita antes e desligada durante as repetições. A mediana é a estatística principal,
porque é menos sensível a interrupções isoladas do sistema operacional do que a média.
"""
from __future__ import annotations

import gc
import os
import platform
import statistics
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Medicao:
    """Tempos, em segundos, de uma ou mais execuções da mesma função com os mesmos argumentos."""
    tempos: list[float] = field(default_factory=list)

    @property
    def repeticoes(self) -> int:
        return len(self.tempos)

    @property
    def mediana(self) -> float:
        return statistics.median(self.tempos) if self.tempos else 0.0

    @property
    def media(self) -> float:
        return statistics.fmean(self.tempos) if self.tempos else 0.0

    @property
    def minimo(self) -> float:
        return min(self.tempos) if self.tempos else 0.0

    @property
    def maximo(self) -> float:
        return max(self.tempos) if self.tempos else 0.0

    @property
    def desvio(self) -> float:
        return statistics.stdev(self.tempos) if len(self.tempos) > 1 else 0.0

    def resumo(self) -> str:
        if self.repeticoes <= 1:
            return formatar_tempo(self.mediana)
        return (f"{formatar_tempo(self.mediana)} (mediana de {self.repeticoes}; "
                f"mín. {formatar_tempo(self.minimo)}, máx. {formatar_tempo(self.maximo)})")


def medir(funcao, *args, repeticoes: int = 1, **kwargs):
    """Executa funcao(*args) `repeticoes` vezes; devolve (resultado da última execução, Medicao)."""
    if repeticoes < 1:
        raise ValueError("o número de repetições deve ser pelo menos 1.")
    med = Medicao()
    gc.collect()
    estava_ligado = gc.isenabled()
    gc.disable()
    try:
        resultado = None
        for _ in range(repeticoes):
            inicio = time.perf_counter()
            resultado = funcao(*args, **kwargs)
            med.tempos.append(time.perf_counter() - inicio)
    finally:
        if estava_ligado:
            gc.enable()
    return resultado, med


def formatar_tempo(segundos: float) -> str:
    """Formata segundos na unidade mais legível (ns, µs, ms ou s)."""
    if segundos < 1e-6:
        return f"{segundos * 1e9:.0f} ns"
    if segundos < 1e-3:
        return f"{segundos * 1e6:.1f} µs"
    if segundos < 1:
        return f"{segundos * 1e3:.2f} ms"
    return f"{segundos:.3f} s"


def ambiente() -> dict[str, str]:
    """Dados do ambiente de execução, para tornar as medições reproduzíveis (RNF06)."""
    info = time.get_clock_info("perf_counter")
    return {
        "data": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "python": f"{platform.python_implementation()} {platform.python_version()}",
        "sistema": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "processador": platform.processor() or "não informado",
        "nucleos_logicos": str(os.cpu_count() or "?"),
        "relogio": f"time.perf_counter (resolução {info.resolution:.1e} s)",
        "executavel": sys.executable,
    }
