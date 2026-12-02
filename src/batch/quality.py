import logging

import great_expectations as gx
import great_expectations.expectations as gxe
from great_expectations.data_context.types.base import ProgressBarsConfig
import pandas as pd
from sqlalchemy import Engine, text

from src.activities import SPORT_PROFILES

logger = logging.getLogger(__name__)

TRAVEL_MODES = [
    "Marche/running",
    "Vélo/Trottinette/Autres",
    "véhicule thermique/électrique",
    "Transports en commun",
]

CRITICAL = {"severity": "critical"}
WARNING = {"severity": "warning"}


class DataQualityError(Exception):
    """Levée quand au moins un test bloquant échoue."""


# ---------- Lecture et préparation des données ----------

def read_salaries(engine: Engine) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(text("SELECT * FROM salaries WHERE actif"), conn)


def read_activities(engine: Engine) -> pd.DataFrame:
    """Activités, avec les colonnes calculées nécessaires aux tests."""
    query = text("""
        SELECT a.*, s.date_embauche
        FROM activites a
        JOIN salaries s USING (id_salarie)
    """)
    with engine.connect() as conn:
        df = pd.read_sql(query, conn)

    now = pd.Timestamp.now(tz="UTC")
    debut = pd.to_datetime(df["date_debut"], utc=True)
    fin = pd.to_datetime(df["date_fin"], utc=True)
    embauche = pd.to_datetime(df["date_embauche"]).dt.tz_localize("UTC")

    df["duree_min"] = (fin - debut).dt.total_seconds() / 60
    df["vitesse_kmh"] = (df["distance_m"] / 1000) / (df["duree_min"] / 60)
    df["dans_le_futur"] = fin > now
    df["avant_embauche"] = debut < embauche
    return df


# ---------- Les suites d'attentes ----------

def salaries_suite() -> gx.ExpectationSuite:
    suite = gx.ExpectationSuite(name="salaries")
    suite.add_expectation(gxe.ExpectTableRowCountToBeBetween(min_value=1, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeUnique(column="id_salarie", meta=CRITICAL))
    for col in ["id_salarie", "nom", "prenom", "salaire_brut"]:
        suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column=col, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(
        column="salaire_brut", min_value=0, strict_min=True, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(
        column="moyen_deplacement", value_set=TRAVEL_MODES, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(
        column="distance_m", min_value=0, max_value=100_000, meta=WARNING))
    return suite


def activities_suite() -> gx.ExpectationSuite:
    suite = gx.ExpectationSuite(name="activites")
    suite.add_expectation(gxe.ExpectTableRowCountToBeBetween(
        min_value=500, max_value=100_000, meta=WARNING))
    for col in ["id_salarie", "date_debut", "date_fin", "type_activite"]:
        suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column=col, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(
        column="type_activite", value_set=list(SPORT_PROFILES), meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(
        column="distance_m", min_value=0, max_value=100_000, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(
        column="duree_min", min_value=1, max_value=600, meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(
        column="dans_le_futur", value_set=[False], meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(
        column="avant_embauche", value_set=[False], meta=CRITICAL))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(
        column="vitesse_kmh", max_value=60, meta=WARNING))
    return suite


# ---------- Validation ----------

def validate(context, name: str, df: pd.DataFrame, suite: gx.ExpectationSuite) -> list[dict]:
    """Valide un DataFrame et renvoie un résumé par attente."""
    batch = (
        context.data_sources.add_pandas(name=name)
        .add_dataframe_asset(name=name)
        .add_batch_definition_whole_dataframe(name=name)
        .get_batch(batch_parameters={"dataframe": df})
    )
    result = batch.validate(
        suite,
        result_format={"result_format": "SUMMARY", "unexpected_index_column_names": ["id_salarie"]},
    )

    summary = []
    for r in result.results:
        cfg = r.expectation_config
        summary.append({
            "table": name,
            "test": cfg.type,
            "colonne": cfg.kwargs.get("column", "-"),
            "gravite": (cfg.meta or {}).get("severity", "critical"),
            "succes": r.success,
            "anomalies": r.result.get("unexpected_count", 0),
            "exemples": [int(i["id_salarie"]) for i in r.result.get("partial_unexpected_index_list", [])][:5],
        })
    return summary


def run_quality_checks(engine: Engine) -> list[dict]:
    """Lance tous les tests. Lève DataQualityError si un test bloquant échoue."""
    context = gx.get_context(mode="ephemeral")
    context.variables.progress_bars = ProgressBarsConfig(globally=False)
    summary = validate(context, "salaries", read_salaries(engine), salaries_suite())
    summary += validate(context, "activites", read_activities(engine), activities_suite())

    for s in summary:
        if s["succes"]:
            logger.info("OK      %-9s %-40s %s", s["table"], s["test"], s["colonne"])
        else:
            level = logging.ERROR if s["gravite"] == "critical" else logging.WARNING
            logger.log(level, "ECHEC   %-9s %-40s %s : %s anomalie(s), salariés %s",
                       s["table"], s["test"], s["colonne"], s["anomalies"], s["exemples"])

    failed = [s for s in summary if not s["succes"] and s["gravite"] == "critical"]
    warned = [s for s in summary if not s["succes"] and s["gravite"] == "warning"]
    logger.info("Qualité : %d test(s), %d échec(s) bloquant(s), %d avertissement(s)",
                len(summary), len(failed), len(warned))
    if failed:
        raise DataQualityError(f"{len(failed)} test(s) bloquant(s) en échec")
    return summary


if __name__ == "__main__":
    from dotenv import load_dotenv

    from src.db import get_engine

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("great_expectations").setLevel(logging.WARNING)
    load_dotenv()
    run_quality_checks(get_engine())