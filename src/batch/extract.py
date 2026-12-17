import unicodedata
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def find_file(path: Path, file_name: str) -> Path:
    target = unicodedata.normalize("NFC", file_name)
    for candidate in path.iterdir():
        if unicodedata.normalize("NFC", candidate.name) == target:
            return candidate
    raise FileNotFoundError(f"{file_name} introuvable dans {path}")


def extract_file(path: Path, file_name: str) -> pd.DataFrame:
    return pd.read_excel(find_file(path, file_name))