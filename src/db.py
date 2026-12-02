import os

from sqlalchemy import URL, Engine, create_engine


def get_engine() -> Engine:
    """Crée la connexion à PostgreSQL à partir des variables d'environnement."""
    url = URL.create(
        drivername="postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", 5432)),
        database=os.environ["POSTGRES_DB"],
    )
    return create_engine(url)