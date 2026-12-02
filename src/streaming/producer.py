import argparse
import json
import logging
import uuid

import numpy as np
import pandas as pd
from confluent_kafka import Producer

from src.activities import COMMENTS, SPORT_PROFILES, draw_session, read_sportifs
from src.streaming.common import TOPIC, get_producer

logger = logging.getLogger(__name__)


def build_live_activity(
    sportifs: pd.DataFrame,
    rng: np.random.Generator,
    id_salarie: int | None = None,
) -> dict:
    """Fabrique une activité qui vient de se terminer, pour un salarié sportif."""
    if id_salarie is None:
        salarie = sportifs.sample(1, random_state=rng).iloc[0]
    else:
        match = sportifs[sportifs["id_salarie"] == id_salarie]
        if match.empty:
            raise ValueError(f"Salarié {id_salarie} introuvable ou sans sport déclaré")
        salarie = match.iloc[0]

    profile = SPORT_PROFILES[salarie["sport_declare"]]
    duree, distance_m = draw_session(profile, rng)
    fin = pd.Timestamp.now(tz="Europe/Paris").floor("s")

    return {
        "event_id": str(uuid.uuid4()),
        "id_salarie": int(salarie["id_salarie"]),
        "type_activite": salarie["sport_declare"],
        "date_debut": (fin - duree).isoformat(),
        "date_fin": fin.isoformat(),
        "distance_m": distance_m,
        "commentaire": rng.choice(COMMENTS) if rng.random() < 0.3 else None,
    }


def publish(producer: Producer, activity: dict) -> None:
    """Publie une activité dans le topic, et attend la confirmation de Redpanda."""
    producer.produce(
        TOPIC,
        key=str(activity["id_salarie"]),
        value=json.dumps(activity, ensure_ascii=False),
    )
    producer.flush(10)
    logger.info("Activité publiée : %s", activity)


if __name__ == "__main__":
    from dotenv import load_dotenv

    from src.db import get_engine

    parser = argparse.ArgumentParser(description="Publie une nouvelle activité dans Redpanda")
    parser.add_argument("--salarie", type=int, help="ID du salarié (sinon, au hasard)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    load_dotenv()

    sportifs = read_sportifs(get_engine())
    activity = build_live_activity(sportifs, np.random.default_rng(), args.salarie)
    publish(get_producer(), activity)