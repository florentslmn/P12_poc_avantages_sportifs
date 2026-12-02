import logging

import pandas as pd
from sqlalchemy import Engine, text

logger = logging.getLogger(__name__)

# Colonnes de la table salaries alimentées par le pipeline
SALARIES_COLUMNS = [
    "id_salarie",
    "nom",
    "prenom",
    "bu",
    "date_embauche",
    "salaire_brut",
    "type_contrat",
    "moyen_deplacement",
    "sport_declare",
    "adresse_hash",
    "distance_m",
]

# Insère un salarié, ou met à jour sa ligne s'il existe déjà
UPSERT_SALARIES = text("""
    INSERT INTO salaries (
        id_salarie, nom, prenom, bu, date_embauche, salaire_brut, type_contrat,
        moyen_deplacement, sport_declare, adresse_hash, distance_m, actif, updated_at
    )
    VALUES (
        :id_salarie, :nom, :prenom, :bu, :date_embauche, :salaire_brut, :type_contrat,
        :moyen_deplacement, :sport_declare, :adresse_hash, :distance_m, TRUE, now()
    )
    ON CONFLICT (id_salarie) DO UPDATE SET
        nom               = EXCLUDED.nom,
        prenom            = EXCLUDED.prenom,
        bu                = EXCLUDED.bu,
        date_embauche     = EXCLUDED.date_embauche,
        salaire_brut      = EXCLUDED.salaire_brut,
        type_contrat      = EXCLUDED.type_contrat,
        moyen_deplacement = EXCLUDED.moyen_deplacement,
        sport_declare     = EXCLUDED.sport_declare,
        adresse_hash      = EXCLUDED.adresse_hash,
        distance_m        = EXCLUDED.distance_m,
        actif             = TRUE,
        updated_at        = now()
""")

# Désactive les salariés encore actifs qui ne sont plus dans le fichier RH
DEACTIVATE_MISSING = text("""
    UPDATE salaries
    SET actif = FALSE, updated_at = now()
    WHERE actif AND NOT (id_salarie = ANY(:ids))
""")

def read_parametres(engine: Engine) -> dict[str, float]:
    """Renvoie les paramètres métier sous forme de dictionnaire {cle: valeur}."""
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT cle, valeur FROM parametres"))
        return {cle: float(valeur) for cle, valeur in rows}

def read_known_distances(engine: Engine) -> dict[int, tuple[str, str, int | None]]:
    """Renvoie {id_salarie: (adresse_hash, moyen_deplacement, distance_m)} déjà en base."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT id_salarie, adresse_hash, moyen_deplacement, distance_m "
                "FROM salaries"
            )
        )
        return {id_: (hash_, mode, distance) for id_, hash_, mode, distance in rows}

def upsert_salaries(engine: Engine, df: pd.DataFrame) -> None:
    """Insère ou met à jour les salariés, et désactive ceux absents du fichier."""
    # 1. Préparer les données
    df = df[SALARIES_COLUMNS].copy()
    df["distance_m"] = df["distance_m"].astype("Int64")
    # Valeurs manquantes pandas (NaN, NA, NaT) -> None, que PostgreSQL comprend comme NULL
    records = df.astype(object).where(df.notna(), None).to_dict("records")
    ids = [r["id_salarie"] for r in records]

    # 2. Écrire, dans une seule transaction
    with engine.begin() as conn:
        conn.execute(UPSERT_SALARIES, records)
        deactivated = conn.execute(DEACTIVATE_MISSING, {"ids": ids}).rowcount

    logger.info("Salariés : %d chargé(s), %d désactivé(s)", len(records), deactivated)

