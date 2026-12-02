import logging
from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text

from src.activities import COMMENTS, SPORT_PROFILES, draw_session, read_sportifs

logger = logging.getLogger(__name__)

ACTIVITIES_PER_YEAR = (3, 40)   # rythme annuel tiré pour chaque salarié
COMMENT_RATE = 0.1              # part des activités avec un commentaire


def generate_activities(
    sportifs: pd.DataFrame,
    end: pd.Timestamp,
    seed: int = 42,
) -> pd.DataFrame:
    """Génère 12 mois d'activités cohérentes avec le sport déclaré de chaque salarié."""
    rng = np.random.default_rng(seed)
    start = end - pd.DateOffset(years=1)
    rows = []

    for s in sportifs.itertuples():
        profile = SPORT_PROFILES.get(s.sport_declare)
        if profile is None:
            logger.warning("Salarié %s : sport sans profil (%s)", s.id_salarie, s.sport_declare)
            continue

        # Pas d'activité avant l'embauche
        first_day = start
        if pd.notna(s.date_embauche):
            first_day = max(start, pd.Timestamp(s.date_embauche, tz=end.tz))
        period_s = (end - first_day).total_seconds()
        if period_s <= 0:
            continue

        # Rythme propre au salarié, proratisé sur la période
        per_year = rng.integers(*ACTIVITIES_PER_YEAR, endpoint=True)
        n = int(round(per_year * period_s / (365 * 24 * 3600)))

        for _ in range(n):
            # Date : un jour au hasard, entre 7 h et 20 h
            day = first_day + timedelta(seconds=float(rng.uniform(0, period_s)))
            debut = day.normalize() + timedelta(minutes=int(rng.integers(7 * 60, 20 * 60)))

            # Durée et distance cohérentes avec le sport
            duree, distance_m = draw_session(profile, rng)

            # Pas d'activité dans le futur
            if debut + duree > end:
                continue

            commentaire = rng.choice(COMMENTS) if rng.random() < COMMENT_RATE else None

            rows.append({
                "id_salarie": s.id_salarie,
                "date_debut": debut,
                "date_fin": debut + duree,
                "type_activite": s.sport_declare,
                "distance_m": distance_m,
                "commentaire": commentaire,
                "source": "historique",
            })

    df = pd.DataFrame(rows)
    df["distance_m"] = df["distance_m"].astype("Int64")
    logger.info("%d activité(s) générée(s) pour %d salarié(s)", len(df), sportifs.shape[0])
    return df.sort_values("date_debut", ignore_index=True)


def load_history(engine: Engine, df: pd.DataFrame) -> None:
    """Remplace l'historique simulé, sans toucher aux activités arrivées en temps réel."""
    with engine.begin() as conn:
        deleted = conn.execute(
            text("DELETE FROM activites WHERE source = 'historique'")
        ).rowcount
        df.to_sql("activites", conn, if_exists="append", index=False)
    logger.info("Historique : %d supprimée(s), %d insérée(s)", deleted, len(df))


if __name__ == "__main__":
    from dotenv import load_dotenv

    from src.db import get_engine

    logging.basicConfig(level=logging.INFO)
    load_dotenv()
    engine = get_engine()

    sportifs = read_sportifs(engine)
    end = pd.Timestamp.now(tz="Europe/Paris")
    df = generate_activities(sportifs, end)
    load_history(engine, df)