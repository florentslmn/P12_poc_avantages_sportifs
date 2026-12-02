import logging
import os
from datetime import datetime
from functools import partial

import requests
from sqlalchemy import Engine, text

from src.streaming.common import run_consumer

logger = logging.getLogger(__name__)

GROUP_ID = "slack-notifier"

READ_NAME = text("SELECT prenom, nom FROM salaries WHERE id_salarie = :id_salarie")

VOWELS = "aeiouyàâäéèêëîïôöùûü"


def de(word: str) -> str:
    """Ajoute 'de' ou 'd'' devant un mot : 'de tennis', 'd'équitation'."""
    return f"d'{word}" if word[:1] in VOWELS else f"de {word}"

def format_duration(seconds: float) -> str:
    """3 960 secondes -> '1 h 06' ; 2 760 secondes -> '46 min'."""
    minutes = round(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d}" if hours else f"{minutes} min"


def format_distance(distance_m: int) -> str:
    """10 879 mètres -> '10,9 km'."""
    return f"{distance_m / 1000:.1f}".replace(".", ",") + " km"


def build_message(activity: dict, prenom: str, nom: str) -> str:
    """Construit la phrase de félicitations publiée dans Slack."""
    debut = datetime.fromisoformat(activity["date_debut"])
    fin = datetime.fromisoformat(activity["date_fin"])
    duree = format_duration((fin - debut).total_seconds())
    sport = activity["type_activite"].lower()

    if activity.get("distance_m"):
        distance = format_distance(activity["distance_m"])
        message = (
            f"Bravo {prenom} {nom.upper()} ! Tu viens de faire {distance} {de(sport)} "
            f"en {duree} ! Quelle énergie ! 🔥🏅"
        )
    else:
        message = f"Magnifique {prenom} {nom.upper()} ! {duree} {de(sport)}, belle séance ! 💪"

    if activity.get("commentaire"):
        message += f"\n💬 « {activity['commentaire']} »"
    return message


def notify_slack(engine: Engine, webhook_url: str, activity: dict) -> None:
    """Publie une activité dans le canal Slack."""
    # 1. Qui est le salarié ?
    with engine.connect() as conn:
        row = conn.execute(READ_NAME, {"id_salarie": activity["id_salarie"]}).first()
    if row is None:
        logger.error("Activité ignorée : salarié %s inconnu", activity["id_salarie"])
        return

    # 2. Construction et envoi du message
    message = build_message(activity, row.prenom, row.nom)
    response = requests.post(webhook_url, json={"text": message}, timeout=10)
    response.raise_for_status()
    logger.info("Message Slack envoyé pour l'activité %s", activity["event_id"])


if __name__ == "__main__":
    from dotenv import load_dotenv

    from src.db import get_engine

    logging.basicConfig(level=logging.INFO)
    load_dotenv()
    run_consumer(GROUP_ID, partial(notify_slack, get_engine(), os.environ["SLACK_WEBHOOK_URL"]))