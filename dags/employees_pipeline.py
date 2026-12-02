from datetime import datetime, timedelta
from airflow.sdk import dag, task


@dag(
    dag_id="employees_pipeline",
    description="Fichiers RH et sport -> distances -> table salaries, puis contrôles qualité",
    schedule="0 2 * * *",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["p12", "batch"],
)
def employees_pipeline():

    @task
    def load_employees():
        """Étape 1 : lancer l'ETL des salariés (le fichier pipeline.py)."""
        from src.batch.pipeline import run_salaries_pipeline
        run_salaries_pipeline()

    @task(retries=0)
    def quality_checks():
        """Étape 2 : vérifier les tables avec Great Expectations (le fichier quality.py)."""
        from src.batch.quality import run_quality_checks
        from src.db import get_engine
        run_quality_checks(get_engine())

    load_employees() >> quality_checks()


employees_pipeline()