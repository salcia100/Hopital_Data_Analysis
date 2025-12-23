"""
Script de statistiques descriptives sur les médicaments (FAERS / openFDA).

Fonctionnalités :
- Charge le dataset nettoyé (dataset_clean_faers_simple.csv)
- Identifie automatiquement la colonne médicament :
    - 'drug_name' ou 'medicinalproduct'
- Identifie automatiquement la colonne date :
    - 'date' ou 'drug_startdate'
- Calcule :
    1) Le Top 20 des médicaments les plus fréquents
    2) La consommation journalière par médicament
- Génère des fichiers CSV exploitables pour analyse ou visualisation

Sorties :
- data/top_drugs.csv       : Top 20 médicaments avec leur fréquence
- data/daily_usage.csv    : Consommation journalière par médicament
- logs/log_pharma_descriptive_<timestamp>.log : journal d'exécution détaillé

Usage :
    python module_pharmacy/pharma_descriptive.py
"""

import os
import pandas as pd
from datetime import datetime

# Racine du projet = parent du dossier "module_pharmacy"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier des données
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

IN_PATH = os.path.join(DATA_DIR, "dataset_clean_faers_simple.csv")
TOP_PATH = os.path.join(DATA_DIR, "top_drugs.csv")
DAILY_PATH = os.path.join(DATA_DIR, "daily_usage.csv")

# Dossier de logs
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_pharma_descriptive_{timestamp}.log")


def log(msg: str) -> None:
    """
    Affiche un message dans la console et l'ajoute dans le fichier de log.

    Args:
        msg: message à afficher/enregistrer.
    """
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "replace").decode("ascii"))

    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


def main():
    log("DEBUG: démarrage du script pharma_descriptive...\n")
    log(f"DEBUG: fichier d'entrée      : {IN_PATH}")
    log(f"DEBUG: fichier de sortie TOP : {TOP_PATH}")
    log(f"DEBUG: fichier de sortie DAY : {DAILY_PATH}")
    log(f"DEBUG: fichier de log        : {LOG_FILE}\n")

    # -------- 1. Chargement du CSV ----------
    log("DEBUG: chargement du dataset CSV...")
    try:
        df = pd.read_csv(
            IN_PATH,
            low_memory=False,
            dtype={
                "report_id": "string",
                "drug_authorizationnumb": "string",
            },
        )
        log(f"OK: {len(df)} lignes chargées depuis {IN_PATH}")
    except FileNotFoundError:
        log(f"ERREUR: fichier introuvable : {IN_PATH}")
        return
    except Exception as e:
        log(f"ERREUR: lecture du CSV : {e}")
        return

    # -------- 2. Détection des colonnes ----------
    log("\nDEBUG: détection des colonnes médicament et date...")

    if "drug_name" in df.columns:
        drug_col = "drug_name"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    elif "medicinalproduct" in df.columns:
        drug_col = "medicinalproduct"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    else:
        log("ERREUR: colonne médicament introuvable (drug_name / medicinalproduct)")
        return

    if "date" in df.columns:
        date_col = "date"
        log(f"OK: colonne date détectée : '{date_col}'")
    elif "drug_startdate" in df.columns:
        date_col = "drug_startdate"
        log(f"OK: colonne date détectée : '{date_col}'")
    else:
        log("ERREUR: aucune colonne de date trouvée (date / drug_startdate)")
        return

    # -------- 3. Parsing des dates ----------
    log("\nDEBUG: conversion des dates...")
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    nb_dates_valides = df[date_col].notna().sum()
    log(f"OK: {nb_dates_valides} dates valides après conversion")

    # -------- 4. Top 20 médicaments ----------
    log("\nDEBUG: calcul du Top 20 des médicaments...")
    top_drugs = df[drug_col].value_counts().head(20)

    try:
        top_drugs.to_csv(TOP_PATH, header=["count"])
        log(f"OK: Top 20 médicaments sauvegardé -> {TOP_PATH}")
    except Exception as e:
        log(f"ERREUR: écriture du fichier top_drugs.csv : {e}")
        return

    log("DEBUG: aperçu Top 5 médicaments :")
    for drug, count in top_drugs.head(5).items():
        log(f"  - {drug} : {count}")

    # -------- 5. Consommation journalière ----------
    log("\nDEBUG: calcul de la consommation journalière par médicament...")
    df["day"] = df[date_col].dt.date

    daily_usage = (
        df.groupby(["day", drug_col])
          .size()
          .reset_index(name="count")
          .sort_values(["day", "count"], ascending=[True, False])
    )

    try:
        daily_usage.to_csv(DAILY_PATH, index=False)
        log(f"OK: consommation journalière sauvegardée -> {DAILY_PATH}")
    except Exception as e:
        log(f"ERREUR: écriture du fichier daily_usage.csv : {e}")
        return

    # -------- 6. Résumé ----------
    log("\n===== RÉSUMÉ DEBUG =====")
    log(f"- Nombre total de lignes analysées : {len(df)}")
    log(f"- Médicaments distincts           : {df[drug_col].nunique()}")
    log(f"- Jours distincts                 : {df['day'].nunique()}")
    log(f"- Top médicaments exportés        : 20")

    log("\nOK: fin du script pharma_descriptive.py")


if __name__ == "__main__":
    main()
