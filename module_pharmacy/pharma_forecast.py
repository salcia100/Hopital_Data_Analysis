"""
Script de prévision de la consommation d’un médicament (FAERS / OpenFDA).

Ce script applique un modèle simple de régression linéaire afin de prévoir
le nombre quotidien de rapports FAERS pour un médicament donné sur une période future.

Fonctionnalités :
- Charge le dataset FAERS nettoyé (dataset_clean_faers_simple.csv)
- Détecte automatiquement la colonne médicament :
    - 'drug_name' ou 'medicinalproduct'
- Détecte automatiquement la colonne date :
    - 'date' ou 'drug_startdate'
- Agrège les occurrences par jour
- Entraîne un modèle de régression linéaire (LinearRegression)
- Génère une prévision sur N jours futurs
- Exporte les résultats dans un fichier CSV
- Génère un fichier de log horodaté détaillant l’exécution

Sorties :
- data/pharma_forecast_<NOM_MEDICAMENT>.csv : prévision journalière
- logs/log_pharma_forecast_<timestamp>.log  : journal d’exécution

Usage :
    python module_pharmacy/pharma_forecast.py
"""

import os
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from datetime import datetime

# Racine du projet
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier data
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

IN_PATH = os.path.join(DATA_DIR, "dataset_clean_faers_simple.csv")

# Dossier logs
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_pharma_forecast_{timestamp}.log")


def log(msg: str) -> None:
    """
    Affiche un message dans la console et l'ajoute au fichier de log.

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


def forecast_drug(drug_name: str, future_days: int = 30):
    log("DEBUG: démarrage de la prévision...\n")
    log(f"DEBUG: médicament cible : {drug_name}")
    log(f"DEBUG: horizon de prévision : {future_days} jours")
    log(f"DEBUG: fichier d'entrée : {IN_PATH}")
    log(f"DEBUG: fichier de log : {LOG_FILE}\n")

    # -------- 1. Chargement du dataset ----------
    log("DEBUG: chargement du dataset FAERS...")
    try:
        df = pd.read_csv(
            IN_PATH,
            low_memory=False,
            dtype={
                "report_id": "string",
                "drug_authorizationnumb": "string",
            },
        )
        log(f"OK: {len(df)} lignes chargées")
    except Exception as e:
        log(f"ERREUR: lecture du CSV : {e}")
        return

    # -------- 2. Détection des colonnes ----------
    log("\nDEBUG: détection des colonnes...")

    if "drug_name" in df.columns:
        drug_col = "drug_name"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    elif "medicinalproduct" in df.columns:
        drug_col = "medicinalproduct"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    else:
        log("ERREUR: colonne médicament introuvable")
        return

    if "date" in df.columns:
        date_col = "date"
        log(f"OK: colonne date détectée : '{date_col}'")
    elif "drug_startdate" in df.columns:
        date_col = "drug_startdate"
        log(f"OK: colonne date détectée : '{date_col}'")
    else:
        log("ERREUR: aucune colonne de date trouvée")
        return

    # -------- 3. Préparation des données ----------
    log("\nDEBUG: préparation des données...")
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    drug_df = df[df[drug_col] == drug_name].copy()
    if drug_df.empty:
        log(f"ATTENTION: aucun historique trouvé pour {drug_name}")
        return

    log(f"OK: {len(drug_df)} lignes pour le médicament {drug_name}")

    drug_df["day"] = drug_df[date_col].dt.date

    daily = (
        drug_df.groupby("day")
        .size()
        .reset_index(name="count")
        .sort_values("day")
    )

    daily["day"] = pd.to_datetime(daily["day"])
    daily = daily.set_index("day").asfreq("D").fillna(0)

    log(f"OK: série temporelle construite ({len(daily)} jours)")

    # -------- 4. Modélisation ----------
    log("\nDEBUG: entraînement du modèle de régression linéaire...")
    daily["t"] = np.arange(len(daily))
    X = daily[["t"]]
    y = daily["count"]

    model = LinearRegression()
    model.fit(X, y)
    log("OK: modèle entraîné")

    # -------- 5. Prévision ----------
    log("\nDEBUG: génération de la prévision...")
    last_t = daily["t"].iloc[-1]
    t_future = np.arange(last_t + 1, last_t + 1 + future_days)

    y_pred = model.predict(t_future.reshape(-1, 1))
    y_pred = np.maximum(y_pred, 0)

    forecast = pd.DataFrame({
        "day": pd.date_range(
            start=daily.index[-1] + pd.Timedelta(days=1),
            periods=future_days,
            freq="D",
        ),
        "predicted_count": y_pred,
    })

    out_path = os.path.join(
        DATA_DIR,
        f"pharma_forecast_{drug_name.replace(' ', '_')}.csv"
    )

    try:
        forecast.to_csv(out_path, index=False)
        log(f"OK: fichier de prévision généré -> {out_path}")
    except Exception as e:
        log(f"ERREUR: écriture du fichier CSV : {e}")
        return

    # -------- 6. Résumé ----------
    log("\n===== RÉSUMÉ DEBUG =====")
    log(f"- Médicament analysé       : {drug_name}")
    log(f"- Jours historiques        : {len(daily)}")
    log(f"- Jours prévus             : {future_days}")
    log(f"- Moyenne prédite (jour)   : {forecast['predicted_count'].mean():.2f}")

    log("\nDEBUG: aperçu des premières prédictions :")
    for _, row in forecast.head(5).iterrows():
        log(f"  - {row['day'].date()} : {row['predicted_count']:.2f}")

    log("\nOK: fin du script pharma_forecast.py")


if __name__ == "__main__":
    TARGET_DRUG = "PARACETAMOL"  # à modifier
    forecast_drug(TARGET_DRUG, future_days=30)
