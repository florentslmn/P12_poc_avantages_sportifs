from datetime import timedelta

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text

# Profil de chaque sport : fourchette de distance (km) et de vitesse (km/h),
# ou fourchette de durée (minutes) pour les sports sans distance
SPORT_PROFILES = {
    "Course à pied":   {"distance_km": (3, 21),   "vitesse_kmh": (8, 14)},
    "Randonnée":       {"distance_km": (5, 25),   "vitesse_kmh": (3, 5)},
    "Natation":        {"distance_km": (0.5, 3),  "vitesse_kmh": (1.5, 3)},
    "Triathlon":       {"distance_km": (20, 55),  "vitesse_kmh": (15, 25)},
    "Voile":           {"distance_km": (5, 40),   "vitesse_kmh": (5, 15)},
    "Équitation":      {"distance_km": (5, 25),   "vitesse_kmh": (6, 12)},
    "Tennis":          {"duree_min": (60, 120)},
    "Football":        {"duree_min": (60, 120)},
    "Rugby":           {"duree_min": (60, 100)},
    "Badminton":       {"duree_min": (45, 90)},
    "Judo":            {"duree_min": (60, 120)},
    "Boxe":            {"duree_min": (45, 90)},
    "Escalade":        {"duree_min": (60, 180)},
    "Tennis de table": {"duree_min": (45, 90)},
    "Basketball":      {"duree_min": (60, 120)},
}

COMMENTS = [
    "Reprise du sport :)",
    "Super séance !",
    "Dur aujourd'hui mais content",
    "Nouveau record perso !",
    "Belle sortie entre collègues",
]


def draw_session(profile: dict, rng: np.random.Generator) -> tuple[timedelta, int | None]:
    """Tire la durée et la distance (en mètres) d'une séance, selon le profil du sport."""
    if "distance_km" in profile:
        distance_km = rng.uniform(*profile["distance_km"])
        vitesse = rng.uniform(*profile["vitesse_kmh"])
        return timedelta(hours=distance_km / vitesse), int(distance_km * 1000)
    duree = timedelta(minutes=int(rng.integers(*profile["duree_min"], endpoint=True)))
    return duree, None


def read_sportifs(engine: Engine) -> pd.DataFrame:
    """Salariés actifs ayant déclaré un sport, triés par ID pour des tirages reproductibles."""
    query = text("""
        SELECT id_salarie, sport_declare, date_embauche
        FROM salaries
        WHERE actif AND sport_declare IS NOT NULL
        ORDER BY id_salarie
    """)
    with engine.connect() as conn:
        return pd.read_sql(query, conn)