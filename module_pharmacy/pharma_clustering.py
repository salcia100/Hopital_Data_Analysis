"""
Script de clustering des médicaments via l'algorithme KMeans.
Analyse des profils d'utilisation des médicaments dans les rapports FAERS / openFDA.

Fonctionnalités :
- Charge le dataset nettoyé (dataset_clean_faers_simple.csv)
- Extrait des caractéristiques par médicament :
    * Fréquence d'apparition (nombre de rapports)
    * Durée moyenne de traitement
    * Jour moyen de la semaine (saisonnalité)
- Normalise les features via StandardScaler
- Applique l'algorithme KMeans pour regrouper les médicaments similaires
- Produit :
    - un résumé dans la console
    - un fichier CSV contenant les médicaments et leur cluster assigné

Sorties :
- data/clustering_medicaments.csv : médicaments avec cluster et features
- logs/log_clustering_medicaments_<timestamp>.log : journal d'exécution détaillé

Usage :
    python module_pharmacy/clustering_medicaments.py
"""

import os
import pandas as pd
from datetime import datetime
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

# Racine du projet = parent du dossier "module_pharmacy"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier contenant les données
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

IN_PATH = os.path.join(DATA_DIR, "dataset_clean_faers_simple.csv")
OUT_PATH = os.path.join(DATA_DIR, "clustering_medicaments.csv")

# Dossier de logs et fichier de log horodaté
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_clustering_medicaments_{timestamp}.log")

# PARAMÈTRES (à ajuster si besoin)
N_CLUSTERS = 3  # nombre de clusters KMeans
RANDOM_STATE = 42  # reproductibilité


def log(msg: str) -> None:
    """
    Affiche un message dans la console et l'ajoute dans le fichier de log.

    Args:
        msg: message à afficher/enregistrer.
    """
    try:
        print(msg)
    except UnicodeEncodeError:
        # Fallback pour Windows : remplacer les caractères Unicode problématiques
        print(msg.encode('ascii', 'replace').decode('ascii'))
    
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        # On ne fait pas planter le script si l'écriture des logs échoue
        pass


def main():
    log("DEBUG: demarrage du script...\n")
    log(f"DEBUG: fichier d'entree      : {IN_PATH}")
    log(f"DEBUG: fichier de log        : {LOG_FILE}")
    log(f"DEBUG: fichier de sortie CSV : {OUT_PATH}\n")
    log(f"DEBUG: parametres clustering : N_CLUSTERS={N_CLUSTERS}, RANDOM_STATE={RANDOM_STATE}\n")

    # -------- 1. Chargement des données ----------
    log("DEBUG: chargement du CSV...")
    try:
        df = pd.read_csv(
            IN_PATH,
            low_memory=False,
            dtype={
                "report_id": "string",
                "drug_authorizationnumb": "string",
            },
        )
        log(f"OK: {len(df)} lignes chargees depuis {IN_PATH}")
    except FileNotFoundError:
        log(f"ERREUR: fichier introuvable : {IN_PATH}")
        return
    except Exception as e:
        log(f"ERREUR: lecture du CSV : {e}")
        return

    # -------- 2. Identification des colonnes ----------
    log("\nDEBUG: verification des colonnes...")
    
    # Colonne médicament
    if "drug_name" in df.columns:
        drug_col = "drug_name"
        log(f"OK: colonne medicament detectee : '{drug_col}'")
    elif "medicinalproduct" in df.columns:
        drug_col = "medicinalproduct"
        log(f"OK: colonne medicament detectee : '{drug_col}'")
    else:
        log("ERREUR: colonne medicament introuvable (drug_name / medicinalproduct)")
        return

    # Colonne de date pour la saisonnalité
    if "date" in df.columns:
        date_col = "date"
        log(f"OK: colonne date detectee : '{date_col}'")
    elif "drug_startdate" in df.columns:
        date_col = "drug_startdate"
        log(f"OK: colonne date detectee : '{date_col}'")
    else:
        log("ERREUR: aucune colonne de date trouvee (date / drug_startdate)")
        return

    # -------- 3. Traitement des dates ----------
    log("\nDEBUG: conversion des dates...")
    try:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        dates_valides = df[date_col].notna().sum()
        log(f"OK: {dates_valides} dates valides sur {len(df)} lignes")
    except Exception as e:
        log(f"ERREUR: conversion des dates : {e}")
        return

    # -------- 4. Calcul de la durée de traitement ----------
    log("\nDEBUG: calcul de la duree de traitement...")
    if "drug_startdate" in df.columns and "drug_enddate" in df.columns:
        try:
            df["drug_startdate"] = pd.to_datetime(df["drug_startdate"], errors="coerce")
            df["drug_enddate"] = pd.to_datetime(df["drug_enddate"], errors="coerce")
            df["duration"] = (df["drug_enddate"] - df["drug_startdate"]).dt.days
            durations_valides = df["duration"].notna().sum()
            log(f"OK: duree calculee pour {durations_valides} lignes")
        except Exception as e:
            log(f"ATTENTION: erreur calcul duree : {e}")
            df["duration"] = 0
    else:
        log("ATTENTION: colonnes drug_startdate/drug_enddate absentes, duree = 0")
        df["duration"] = 0

    df["duration"] = df["duration"].fillna(0).clip(lower=0)
    log(f"OK: duree moyenne des traitements : {df['duration'].mean():.2f} jours")

    # -------- 5. Extraction du jour de la semaine ----------
    log("\nDEBUG: extraction du jour de la semaine...")
    try:
        df["dow"] = df[date_col].dt.dayofweek  # 0=lundi, 6=dimanche
        log("OK: jour de la semaine extrait (0=lundi, 6=dimanche)")
    except Exception as e:
        log(f"ERREUR: extraction jour de la semaine : {e}")
        return

    # -------- 6. Agrégation par médicament ----------
    log("\nDEBUG: agregation des features par medicament...")
    try:
        features = (
            df.groupby(drug_col)
              .agg(
                  frequency=(drug_col, "count"),
                  mean_duration=("duration", "mean"),
                  mean_dow=("dow", "mean"),
              )
        )
        log(f"OK: {len(features)} medicaments uniques avec features agregees")
    except Exception as e:
        log(f"ERREUR: agregation des features : {e}")
        return

    log("\nDEBUG: statistiques des features :")
    log(f"  - Frequence min/max     : {features['frequency'].min()} / {features['frequency'].max()}")
    log(f"  - Duree moyenne min/max : {features['mean_duration'].min():.2f} / {features['mean_duration'].max():.2f} jours")
    log(f"  - Jour moyen min/max    : {features['mean_dow'].min():.2f} / {features['mean_dow'].max():.2f}")

    # -------- 7. Normalisation ----------
    log("\nDEBUG: normalisation des features (StandardScaler)...")
    try:
        scaler = StandardScaler()
        X = scaler.fit_transform(features)
        log(f"OK: features normalisees, shape = {X.shape}")
    except Exception as e:
        log(f"ERREUR: normalisation : {e}")
        return

    # -------- 8. Clustering KMeans ----------
    log(f"\nDEBUG: application du clustering KMeans (n_clusters={N_CLUSTERS})...")
    try:
        kmeans = KMeans(n_clusters=N_CLUSTERS, random_state=RANDOM_STATE)
        clusters = kmeans.fit_predict(X)
        log(f"OK: clustering effectue, inertie = {kmeans.inertia_:.2f}")
    except Exception as e:
        log(f"ERREUR: clustering KMeans : {e}")
        return

    features["cluster"] = clusters

    # -------- 9. Analyse des clusters ----------
    log("\nDEBUG: analyse de la distribution des clusters :")
    cluster_counts = features["cluster"].value_counts().sort_index()
    for cluster_id, count in cluster_counts.items():
        log(f"  - Cluster {cluster_id} : {count} medicaments ({count/len(features)*100:.1f}%)")

    log("\nDEBUG: statistiques moyennes par cluster :")
    cluster_stats = features.groupby("cluster").agg({
        "frequency": "mean",
        "mean_duration": "mean",
        "mean_dow": "mean"
    })
    for cluster_id, row in cluster_stats.iterrows():
        log(f"  - Cluster {cluster_id} :")
        log(f"    Frequence moyenne     : {row['frequency']:.2f}")
        log(f"    Duree moyenne         : {row['mean_duration']:.2f} jours")
        log(f"    Jour moyen semaine    : {row['mean_dow']:.2f}")

    # -------- 10. Export ----------
    log("\nDEBUG: export du fichier CSV...")
    try:
        features.to_csv(OUT_PATH)
        log(f"OK: fichier genere -> {OUT_PATH}")
    except Exception as e:
        log(f"ERREUR: ecriture du fichier CSV : {e}")
        return

    log("\n===== RESUME DEBUG =====")
    log(f"- Lignes analysees            : {len(df)}")
    log(f"- Medicaments uniques         : {len(features)}")
    log(f"- Nombre de clusters          : {N_CLUSTERS}")
    log(f"- Features utilisees          : frequency, mean_duration, mean_dow")
    log(f"- Inertie du modele           : {kmeans.inertia_:.2f}")

    log("\nDEBUG: apercu des medicaments par cluster :")
    for cluster_id in range(N_CLUSTERS):
        cluster_drugs = features[features["cluster"] == cluster_id].nlargest(3, "frequency")
        log(f"\n  Cluster {cluster_id} - Top 3 medicaments :")
        for drug, row in cluster_drugs.iterrows():
            log(f"    - {drug}")
            log(f"      Frequence: {row['frequency']}, Duree: {row['mean_duration']:.2f}j, Jour: {row['mean_dow']:.2f}")

    log("\nOK: fin du script clustering_medicaments.py")


if __name__ == "__main__":
    main()