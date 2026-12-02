from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw" 

def extract_file(path: Path, file_name: str) -> pd.DataFrame:
    return pd.read_excel(path / file_name)

