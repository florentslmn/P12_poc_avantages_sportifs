from datetime import datetime, timedelta
from airflow.sdk import dag, task


@dag(
    dag_id="init_history",
    description="Génère 12 mois d'activités simulées, puis contrôles qualité",
    schedule=None,
    start_date=datetime(2026, 11, 1),
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["p12", "batch"],
)
def init_history():

    @task
    def generate_history():
        """Étape 1 : générer 12 mois d'activités simulées (le fichier generate_activities.py)."""
        import pandas as pd
        from src.activities import read_sportifs
        from src.batch.generate_activities import generate_activities, load_history
        from src.db import get_engine

        engine = get_engine()
        sportifs = read_sportifs(engine)
        end = pd.Timestamp.now(tz="Europe/Paris")
        df = generate_activities(sportifs, end)
        load_history(engine, df)

    @task(retries=0)
    def quality_checks():
        """Étape 2 : vérifier les tables avec Great Expectations (le fichier quality.py)."""
        from src.batch.quality import run_quality_checks
        from src.db import get_engine
        run_quality_checks(get_engine())

    generate_history() >> quality_checks()


init_history()