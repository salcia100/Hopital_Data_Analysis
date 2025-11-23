"""
Script de construction d'un dataset FAERS / openFDA nettoyé
à partir des fichiers JSON présents dans data/openfda_drug_events.

Fonctionnalités :
- Parcours récursif de tous les fichiers .json dans data/openfda_drug_events/
- Extraction des informations principales :
    * informations du rapport (dates, sérieux, identifiants…)
    * informations patient (âge, sexe, poids…)
    * réaction principale + liste des réactions
    * médicament principal (suspect si possible)
- Nettoyage minimal :
    * suppression des enregistrements sans réaction principale ou sans nom de médicament
    * conversion des âges et dates dans un format exploitable
- Logs : un fichier horodaté est créé dans logs/
- Export :
    * dataset_clean_faers_simple.csv dans le dossier data/

Usage :
    python scripts/faers_dataset_cleaning.py
"""

import os
import json
import pandas as pd
from tqdm import tqdm
from datetime import datetime

# ---------------------------------
# 0) Chemins de base du projet
# ---------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_FOLDER = os.path.join(BASE_DIR, "data", "openfda_drug_events")
OUTPUT_FILE = os.path.join(BASE_DIR, "data", "dataset_clean_faers_simple.csv")

# Dossier et fichier de logs
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_convert_dataset_{timestamp}.txt")


def log(msg: str):
    """Affiche un message et l'enregistre dans un fichier de log."""
    print(msg)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except:
        pass


log("=== DÉBUT faers_dataset_cleaning.py ===")
log(f"Dossier JSON : {BASE_FOLDER}")
log(f"Fichier CSV de sortie : {OUTPUT_FILE}")
log(f"Fichier log : {LOG_FILE}\n")


# -------------------------------
# 1) Extraction d’un enregistrement
# -------------------------------
def extract_record(r: dict) -> dict:
    patient = r.get("patient", {}) or {}
    reactions = patient.get("reaction", []) or []
    drugs = patient.get("drug", []) or []

    # Réactions
    reaction_terms = [
        react.get("reactionmeddrapt")
        for react in reactions
        if isinstance(react, dict) and react.get("reactionmeddrapt")
    ]
    main_reaction = reaction_terms[0] if reaction_terms else None

    # Médicament principal
    main_drug = {}
    if drugs:
        for d in drugs:
            if isinstance(d, dict) and d.get("drugcharacterization") == "1":
                main_drug = d
                break
        if not main_drug:
            main_drug = drugs[0] if isinstance(drugs[0], dict) else {}

    record = {
        # Rapport
        "report_id": r.get("safetyreportid"),
        "transmission_date": r.get("transmissiondate"),
        "serious": r.get("serious"),
        "receivedate": r.get("receivedate"),
        "receiptdate": r.get("receiptdate"),

        # Patient
        "age": patient.get("patientonsetage"),
        "age_unit": patient.get("patientonsetageunit"),
        "weight": patient.get("patientweight"),
        "sex": patient.get("patientsex"),

        # Réactions
        "main_reaction": main_reaction,
        "all_reactions": reaction_terms,

        # Médicament
        "drug_name": main_drug.get("medicinalproduct"),
        "drug_route": main_drug.get("drugadministrationroute"),
        "drug_indication": main_drug.get("drugindication"),

        # Pour tri / analyse
        "date": r.get("receivedate"),
    }
    return record


# ------------------------------------------
# 2) Lecture de tous les fichiers JSON FAERS
# ------------------------------------------
clean_records = []
json_files = []

for root, dirs, files in os.walk(BASE_FOLDER):
    for f in files:
        if f.endswith(".json"):
            json_files.append(os.path.join(root, f))

log(f"Nombre de fichiers JSON trouvés : {len(json_files)}")

if len(json_files) == 0:
    log("⚠ Aucun fichier JSON trouvé dans data/openfda_drug_events/")
    raise SystemExit(1)

for path in tqdm(json_files, desc="Traitement JSON"):
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
            for r in data.get("results", []):
                if isinstance(r, dict):
                    clean_records.append(extract_record(r))
    except Exception as e:
        log(f"Erreur fichier : {path} — {e}")

log(f"Nombre total d'enregistrements extraits : {len(clean_records)}")


# --------------------------
# 3) Nettoyage minimal
# --------------------------
df = pd.DataFrame(clean_records)

if df.empty:
    log("⚠ Dataset vide.")
    raise SystemExit(1)

df.dropna(subset=["main_reaction", "drug_name"], inplace=True)
df["age"] = pd.to_numeric(df["age"], errors="coerce")

df["date"] = pd.to_datetime(df["date"], format="%Y%m%d", errors="coerce")
df["date"] = df["date"].astype(str)

log("Nettoyage terminé.")
log(f"Nombre final d’enregistrements : {len(df)}")


# --------------------------
# 4) Export CSV
# --------------------------
df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")

log(f"Export CSV terminé : {OUTPUT_FILE}")
log("=== FIN faers_dataset_cleaning.py ===")
