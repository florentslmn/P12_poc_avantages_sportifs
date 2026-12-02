import pandas as pd
import logging

logger = logging.getLogger(__name__)
def clean_rh(df: pd.DataFrame) -> pd.DataFrame:
    """Nettoie le fichier RH : sélection, renommage, types et contrôles."""
    rename_mapping = {
        "ID salarié": "id_salarie",
        "Nom": "nom",
        "Prénom": "prenom",
        "BU": "bu",
        "Date d'embauche": "date_embauche",
        "Salaire brut": "salaire_brut",
        "Type de contrat": "type_contrat",
        "Adresse du domicile": "adresse",
        "Moyen de déplacement": "moyen_deplacement",
    }

    # 1. Sélection et renommage
    df = df[list(rename_mapping)].rename(columns=rename_mapping)

    # 2. Espaces superflus et cellules vides
    text_cols = df.select_dtypes(include=["object", "string"]).columns
    df[text_cols] = df[text_cols].apply(lambda col: col.str.strip())
    df = df.replace("", pd.NA)

    # 3. Types attendus (valeur invalide -> NaN)
    df["salaire_brut"] = pd.to_numeric(df["salaire_brut"], errors="coerce")
    df["date_embauche"] = pd.to_datetime(df["date_embauche"], errors="coerce")

    # 4. Doublons exacts
    df = df.drop_duplicates()

    # 5. ID manquant -> arrêt
    if df["id_salarie"].isna().any():
        raise ValueError("Fichier RH : ID salarié manquant")

    # 6. ID en double avec des valeurs différentes -> arrêt
    if df["id_salarie"].duplicated().any():
        raise ValueError("Fichier RH : ID salarié en double avec des valeurs différentes")

    # 7. Valeurs obligatoires manquantes -> ligne écartée et signalée
    required = ["nom", "prenom", "salaire_brut"]
    invalid = df[required].isna().any(axis=1)
    if invalid.any():
        logger.warning(
            "Fichier RH : %d ligne(s) écartée(s), valeurs manquantes. ID : %s",
            invalid.sum(),
            df.loc[invalid, "id_salarie"].tolist(),
        )
        df = df[~invalid]

    return df

def clean_sport(df: pd.DataFrame) -> pd.DataFrame:
    """Nettoie le fichier sportif : sélection, renommage, libellés et contrôles."""
    rename_mapping = {
        "ID salarié": "id_salarie",
        "Pratique d'un sport": "sport_declare",
    }
    # Corrections des libellés de sport : {valeur dans le fichier: valeur corrigée}
    sport_corrections = {
        "Runing": "Course à pied",
    }

    # 1. Sélection et renommage
    df = df[list(rename_mapping)].rename(columns=rename_mapping)

    # 2. Espaces superflus et cellules vides
    df["sport_declare"] = df["sport_declare"].str.strip()
    df = df.replace("", pd.NA)

    # 3. Correction des libellés
    df["sport_declare"] = df["sport_declare"].replace(sport_corrections)

    # 4. Doublons exacts
    df = df.drop_duplicates()

    # 5. ID manquant -> arrêt
    if df["id_salarie"].isna().any():
        raise ValueError("Fichier sportif : ID salarié manquant")

    # 6. ID en double avec des valeurs différentes -> arrêt
    if df["id_salarie"].duplicated().any():
        raise ValueError("Fichier sportif : ID salarié en double avec des valeurs différentes")

    return df

def merge_df(df_rh: pd.DataFrame, df_sport: pd.DataFrame) -> pd.DataFrame:
    return df_rh.merge(
        df_sport,
        how="left",
        on="id_salarie",
        validate="one_to_one"
    )

