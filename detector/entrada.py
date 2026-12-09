"""Entrada de textos por arquivo (RF02) com mensagens de erro claras (RF13, T08)."""
from __future__ import annotations

from pathlib import Path


class ErroEntrada(Exception):
    """Erro de leitura ou de parâmetro apresentado ao usuário sem encerrar o programa de forma inesperada."""


def ler_arquivo(caminho) -> str:
    """Lê um arquivo de texto simples em UTF-8 (aceita BOM). Lança ErroEntrada com mensagem em português."""
    p = Path(caminho)
    try:
        if p.is_dir():
            raise ErroEntrada(f"'{p}' é uma pasta, não um arquivo de texto.")
        return p.read_text(encoding="utf-8-sig")
    except ErroEntrada:
        raise
    except FileNotFoundError:
        raise ErroEntrada(f"Arquivo não encontrado: '{p}'.") from None
    except PermissionError:
        raise ErroEntrada(f"Sem permissão para ler o arquivo '{p}'.") from None
    except UnicodeDecodeError as exc:
        raise ErroEntrada(
            f"O arquivo '{p}' não está em UTF-8 (byte inválido na posição {exc.start}). "
            "Salve-o como 'UTF-8' e tente novamente.") from None
    except OSError as exc:
        raise ErroEntrada(f"Não foi possível ler '{p}': {exc.strerror or exc}.") from None
