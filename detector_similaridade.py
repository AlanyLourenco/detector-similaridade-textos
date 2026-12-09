"""Ponto de entrada: python detector_similaridade.py [opções]  (python detector_similaridade.py -h)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from detector.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
