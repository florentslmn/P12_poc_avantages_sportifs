import logging
from functools import partial

from sqlalchemy import Engine, text
from sqlalchemy.exc import DataError, IntegrityError

from src.streaming.common import run_consumer

logger = logging.getLogger(__name__)

GROUP_ID = "db-writer"

INSERT_ACTIVITY = text("""
    INSERT INTO activites (
        event_id, id_salarie, date_debut, date_fin,
        type_activite, distance_m, commentaire, source
    )
    VALUES (
        :event_id, :id_salarie, :date_debut, :date_fin,
        :type_activite, :distance_m, :commentaire, 'live'
    )
    ON CONFLICT (event_id) DO NOTHING
""")


def save_activity(engine: Engine, activity: dict) -> None:
    """Enregistre une activité en base, sans doublon."""
    params = {
        "event_id": activity["event_id"],
        "id_salarie": activity["id_salarie"],
        "date_debut": activity["date_debut"],
        "date_fin": activity["date_fin"],
        "type_activite": activity["type_activite"],
        "distance_m": activity.get("distance_m"),
        "commentaire": activity.get("commentaire"),
    }
    try:
        with engine.begin() as conn:
            inserted = conn.execute(INSERT_ACTIVITY, params).rowcount
    except (IntegrityError, DataError) as exc:
        logger.error("Activité ignorée : refusée par la base (%s)", exc.orig)
        return

    if inserted == 0:
        logger.info("Activité %s déjà enregistrée", params["event_id"])
    else:
        logger.info("Activité %s enregistrée", params["event_id"])


if __name__ == "__main__":
    from dotenv import load_dotenv

    from src.db import get_engine

    logging.basicConfig(level=logging.INFO)
    load_dotenv()
    run_consumer(GROUP_ID, partial(save_activity, get_engine()))