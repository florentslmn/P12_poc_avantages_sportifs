import logging
import os

from dotenv import load_dotenv

from src.batch.distance import add_distances
from src.batch.extract import RAW_DIR, extract_file
from src.batch.load import read_known_distances, upsert_salaries
from src.batch.transform import clean_rh, clean_sport, merge_df
from src.db import get_engine

logger = logging.getLogger(__name__)

RH_FILE = "Données+RH.xlsx"
SPORT_FILE = "Données+Sportive.xlsx"


def run_salaries_pipeline() -> None:
    """Fichiers RH et sportif -> nettoyage -> distances -> table salaries."""
    engine = get_engine()
    api_key = os.environ["GOOGLE_MAPS_API_KEY"]

    # Extract
    df_rh = extract_file(RAW_DIR, RH_FILE)
    df_sport = extract_file(RAW_DIR, SPORT_FILE)

    # Transform
    df = merge_df(clean_rh(df_rh), clean_sport(df_sport))

    # Distances (API seulement pour les nouveaux ou les déménagés)
    known = read_known_distances(engine)
    df = add_distances(df, api_key, known)

    # Load 
    upsert_salaries(engine, df)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    load_dotenv()
    run_salaries_pipeline()