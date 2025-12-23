"""
Script d'extraction de règles d'association entre médicaments via l'algorithme Apriori.
Analyse des co-prescriptions dans les rapports FAERS / openFDA.

Fonctionnalités :
- Charge le dataset nettoyé (dataset_clean_faers_simple.csv)
- Filtre les médicaments fréquents (apparaissant >= MIN_DRUG_COUNT fois)
- Construit des transactions par report_id (paniers de médicaments)
- Applique l'algorithme Apriori pour extraire les itemsets fréquents
- Génère les règles d'association (A ⇒ B) avec métriques (support, confidence, lift)
- Produit :
    - un résumé dans la console
    - un fichier CSV contenant toutes les règles d'association

Sorties :
- data/pharma_association_rules.csv : règles d'association générées
- logs/log_pharma_apriori_<timestamp>.log : journal d'exécution détaillé

Usage :
    python module_pharmacy/pharma_apriori.py
"""

import os
import pandas as pd
from datetime import datetime
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

# Racine du projet = parent du dossier "module_pharmacy"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier contenant les données
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

IN_PATH = os.path.join(DATA_DIR, "dataset_clean_faers_simple.csv")
OUT_PATH = os.path.join(DATA_DIR, "pharma_association_rules.csv")

# Dossier de logs et fichier de log horodaté
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_pharma_apriori_{timestamp}.log")

# PARAMÈTRES (à ajuster si besoin)
MIN_DRUG_COUNT = 50       # médicament doit apparaître au moins 50 fois
MAX_TRANSACTIONS = 50000  # max transactions pour limiter la RAM
MIN_SUPPORT = 0.0005      # ~25 occurrences sur 50 000
MIN_CONFIDENCE = 0.1      # 10%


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
    log("DEBUG: démarrage du script...\n")
    log(f"DEBUG: fichier d'entrée      : {IN_PATH}")
    log(f"DEBUG: fichier de log        : {LOG_FILE}")
    log(f"DEBUG: fichier de sortie CSV : {OUT_PATH}\n")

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
        log(f"OK: {len(df)} lignes chargées depuis {IN_PATH}")
    except FileNotFoundError:
        log(f"ERREUR: fichier introuvable : {IN_PATH}")
        return
    except Exception as e:
        log(f"ERREUR: lecture du CSV : {e}")
        return

    # -------- 1. Colonnes utiles ----------
    log("\nDEBUG: vérification des colonnes...")
    if "report_id" not in df.columns:
        log("ERREUR: colonne 'report_id' manquante dans dataset_clean_faers_simple.csv")
        return

    if "drug_name" in df.columns:
        drug_col = "drug_name"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    elif "medicinalproduct" in df.columns:
        drug_col = "medicinalproduct"
        log(f"OK: colonne médicament détectée : '{drug_col}'")
    else:
        log("ERREUR: colonne médicament introuvable (drug_name / medicinalproduct)")
        return

    # -------- 2. Filtrer sur les médicaments fréquents ----------
    log("\nDEBUG: calcul des fréquences des médicaments...")
    drug_counts = df[drug_col].value_counts()
    log(f"OK: nombre total de médicaments distincts : {len(drug_counts)}")

    frequent_drugs = drug_counts[drug_counts >= MIN_DRUG_COUNT].index
    log(f"OK: médicaments conservés (appearing >= {MIN_DRUG_COUNT} fois) : {len(frequent_drugs)}")

    df = df[df[drug_col].isin(frequent_drugs)].copy()
    log(f"OK: {len(df)} lignes conservées après filtrage des médicaments fréquents")

    # -------- 3. Construire les transactions ----------
    log("\nDEBUG: construction des transactions par report_id...")
    transactions = (
        df.groupby("report_id")[drug_col]
        .apply(list)
        .reset_index(name="drug_list")
    )
    log(f"OK: {len(transactions)} transactions construites")

    # Nettoyage des listes
    def clean_list(lst):
        cleaned = []
        for x in lst:
            if pd.isna(x):
                continue
            s = str(x).strip()
            if s == "" or s.lower() == "nan":
                continue
            cleaned.append(s.upper())
        # ⚠ ICI : on supprime les doublons dans une même transaction
        cleaned = sorted(set(cleaned))
        return cleaned

    log("DEBUG: nettoyage des listes de médicaments...")
    transactions["drug_list"] = transactions["drug_list"].apply(clean_list)

    # Supprimer les transactions avec moins de 2 médicaments DIFFÉRENTS
    transactions["len"] = transactions["drug_list"].map(len)
    log("\nDEBUG: distribution des tailles de paniers avant filtrage len>=2 :")
    size_dist = transactions["len"].value_counts().sort_index().head(10)
    for size, count in size_dist.items():
        log(f"  - Taille {size} : {count} transactions")

    transactions = transactions[transactions["len"] >= 2].copy()
    transactions.drop(columns=["len"], inplace=True)
    log(f"\nOK: {len(transactions)} transactions après filtrage (len>=2)")

    if len(transactions) == 0:
        log("ATTENTION: aucune transaction avec ≥ 2 médicaments différents. Pas de règles possibles.")
        return

    # -------- 4. Échantillonnage pour limiter la taille ----------
    if len(transactions) > MAX_TRANSACTIONS:
        log(f"\nDEBUG: dataset très grand, échantillonnage à {MAX_TRANSACTIONS} transactions...")
        transactions = transactions.sample(n=MAX_TRANSACTIONS, random_state=42).reset_index(drop=True)
        log(f"OK: échantillonnage effectué, {len(transactions)} transactions conservées")

    log("\nDEBUG: exemple de transactions après filtrage :")
    for idx, row in transactions.head(3).iterrows():
        log(f"  - Transaction {row['report_id']}: {row['drug_list'][:3]}...")

    # -------- 5. Encodage one-hot ----------
    log("\nDEBUG: encodage one-hot (TransactionEncoder)...")
    try:
        te = TransactionEncoder()
        te_array = te.fit(transactions["drug_list"]).transform(transactions["drug_list"])
        df_onehot = pd.DataFrame(te_array, columns=te.columns_)
        log(f"OK: shape de la matrice one-hot : {df_onehot.shape}")
    except Exception as e:
        log(f"ERREUR: encodage one-hot : {e}")
        return

    # -------- 6. Itemsets fréquents ----------
    log("\nDEBUG: calcul des itemsets fréquents (Apriori)...")
    try:
        freq = apriori(df_onehot, min_support=MIN_SUPPORT, use_colnames=True)
        log(f"OK: {len(freq)} itemsets fréquents trouvés")
    except Exception as e:
        log(f"ERREUR: calcul Apriori : {e}")
        return

    if freq.empty:
        log("ATTENTION: aucun itemset fréquent trouvé. Essaie de baisser MIN_SUPPORT ou MIN_DRUG_COUNT.")
        return

    # On sépare pour debug : itemsets de taille 1 vs ≥ 2
    freq["item_len"] = freq["itemsets"].apply(len)
    size_1_count = (freq["item_len"] == 1).sum()
    size_2plus_count = (freq["item_len"] >= 2).sum()
    log(f"\nOK: nombre d'itemsets de taille 1 : {size_1_count}")
    log(f"OK: nombre d'itemsets de taille >= 2 : {size_2plus_count}")

    freq_pairs = freq[freq["item_len"] >= 2]
    if freq_pairs.empty:
        log("ATTENTION: aucun itemset de taille >= 2 n'est fréquent → impossible d'avoir des règles A⇒B.")
        return

    # -------- 7. Règles d'association ----------
    log("\nDEBUG: calcul des règles d'association...")
    try:
        rules = association_rules(freq, metric="confidence", min_threshold=MIN_CONFIDENCE)
        log(f"OK: {len(rules)} règles d'association calculées")
    except Exception as e:
        log(f"ERREUR: calcul des règles d'association : {e}")
        return

    if rules.empty:
        log("ATTENTION: aucune règle d'association trouvée. Essaie de baisser MIN_CONFIDENCE ou MIN_SUPPORT.")
        return

    rules = rules.sort_values("confidence", ascending=False)

    try:
        rules.to_csv(OUT_PATH, index=False)
        log(f"\nOK: fichier généré -> {OUT_PATH}")
    except Exception as e:
        log(f"ERREUR: écriture du fichier CSV : {e}")
        return

    log("\n===== RÉSUMÉ DEBUG =====")
    log(f"- Transactions analysées      : {len(transactions)}")
    log(f"- Itemsets fréquents          : {len(freq)}")
    log(f"- Règles d'association        : {len(rules)}")
    log(f"- Support minimum             : {MIN_SUPPORT}")
    log(f"- Confidence minimum          : {MIN_CONFIDENCE}")

    log("\nDEBUG: apercu des meilleures regles :")
    for idx, row in rules.head(5).iterrows():
        antecedent = list(row['antecedents'])[0] if len(row['antecedents']) == 1 else row['antecedents']
        consequent = list(row['consequents'])[0] if len(row['consequents']) == 1 else row['consequents']
        log(f"  - {antecedent} => {consequent}")
        log(f"    Support: {row['support']:.4f}, Confidence: {row['confidence']:.4f}, Lift: {row['lift']:.4f}")

    log("\nOK: fin du script pharma_apriori.py")


if __name__ == "__main__":
    main()