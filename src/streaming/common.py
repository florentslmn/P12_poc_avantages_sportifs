import json
import logging
import os
from typing import Callable

from confluent_kafka import Consumer, Producer

logger = logging.getLogger(__name__)

TOPIC = "activites"
REQUIRED_FIELDS = ("event_id", "id_salarie", "type_activite", "date_debut", "date_fin")


def _brokers() -> str:
    return os.environ.get("REDPANDA_BROKERS", "localhost:19092")


def get_producer() -> Producer:
    """Crée un producteur connecté à Redpanda."""
    return Producer({"bootstrap.servers": _brokers()})


def get_consumer(group_id: str) -> Consumer:
    """Crée un consommateur Redpanda, qui confirme ses lectures lui-même."""
    return Consumer({
        "bootstrap.servers": _brokers(),
        "group.id": group_id,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })


def parse_activity(raw: bytes) -> dict | None:
    """Transforme un message en activité, ou renvoie None s'il est invalide."""
    try:
        activity = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("Message ignoré : JSON invalide")
        return None
    missing = [f for f in REQUIRED_FIELDS if activity.get(f) is None]
    if missing:
        logger.error("Message ignoré : champs manquants %s", missing)
        return None
    return activity


def run_consumer(group_id: str, handle_activity: Callable[[dict], None]) -> None:
    """Boucle d'écoute commune : lit le topic et confie chaque activité valide à handle_activity."""
    consumer = get_consumer(group_id)
    consumer.subscribe([TOPIC])
    logger.info("Consommateur %s à l'écoute du topic %s", group_id, TOPIC)
    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                logger.error("Erreur Redpanda : %s", msg.error())
                continue
            activity = parse_activity(msg.value())
            if activity is not None:
                handle_activity(activity)
            consumer.commit(message=msg, asynchronous=False)
    except KeyboardInterrupt:
        logger.info("Arrêt demandé")
    finally:
        consumer.close()