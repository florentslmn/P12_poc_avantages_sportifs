import hashlib
import logging
import os

import pandas as pd
import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
COMPANY_ADDRESS = "1362 Av. des Platanes, 34970 Lattes"

# Mode de déplacement déclaré -> mode de calcul Google
TRAVEL_MODES = {
    "Marche/running": "WALK",
    "Vélo/Trottinette/Autres": "BICYCLE",
    "véhicule thermique/électrique": "BICYCLE",
    "Transports en commun": "BICYCLE",
}


def get_distance_m(
    origin: str,
    travel_mode: str,
    api_key: str,
    destination: str = COMPANY_ADDRESS,
) -> int | None:
    """Renvoie la distance en mètres, ou None si aucun trajet n'est trouvé."""
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.distanceMeters",
    }
    body = {
        "origin": {"address": origin},
        "destination": {"address": destination},
        "travelMode": travel_mode,
    }
    response = requests.post(ROUTES_URL, json=body, headers=headers, timeout=10)
    response.raise_for_status()

    routes = response.json().get("routes")
    if not routes:
        return None
    return routes[0]["distanceMeters"]


def hash_address(address: str) -> str:
    """Renvoie l'empreinte SHA-256 d'une adresse."""
    return hashlib.sha256(address.lower().encode("utf-8")).hexdigest()


def add_distances(
    df: pd.DataFrame,
    api_key: str,
    known: dict[int, tuple[str, str, int | None]] | None = None,
) -> pd.DataFrame:
    """Ajoute adresse_hash et distance_m. N'appelle l'API que si nécessaire.

    known : {id_salarie: (adresse_hash, moyen_deplacement, distance_m)} déjà en base.
    """
    known = known or {}
    df = df.copy()
    df["adresse_hash"] = df["adresse"].apply(hash_address)

    distances = []
    api_calls = 0
    cache_hits = 0
    for row in df.itertuples():
        # 1. Déjà connu, adresse et mode inchangés -> on reprend la distance
        cached = known.get(row.id_salarie)
        if (
            cached
            and cached[0] == row.adresse_hash
            and cached[1] == row.moyen_deplacement
        ):
            distances.append(cached[2])
            cache_hits += 1
            continue

        # 2. Mode de déplacement inconnu -> signalé, pas de distance
        mode = TRAVEL_MODES.get(row.moyen_deplacement)
        if mode is None:
            logger.warning("Salarié %s : mode de déplacement inconnu", row.id_salarie)
            distances.append(None)
            continue

        # 3. Sinon -> appel à l'API
        distance = get_distance_m(row.adresse, mode, api_key)
        api_calls += 1
        if distance is None:
            logger.warning("Salarié %s : aucun trajet trouvé", row.id_salarie)
        distances.append(distance)

    df["distance_m"] = distances
    logger.info(
        "Distances : %d appel(s) API, %d reprise(s) du cache, %d ignoré(s)",
        api_calls,
        cache_hits,
        len(df) - api_calls - cache_hits,
    )
    return df