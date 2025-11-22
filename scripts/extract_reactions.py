"""
Script d'extraction des termes de réactions (reactionmeddrapt) depuis les fichiers JSON
FAERS / openFDA.

Fonctionnalités :
- Parcourt récursivement tous les fichiers .json dans data/openfda_drug_events/
- Compte le nombre total de fichiers JSON détectés et valides
- Extrait tous les termes de réactions (reactionmeddrapt)
- Produit :
    - un résumé dans la console
    - un fichier texte contenant toutes les réactions uniques (triées)

Sorties :
- docs/all_reactions.txt : liste des réactions uniques
- logs/log_extract_reactions_<timestamp>.txt : journal d'exécution détaillé

Usage :
    python scripts/extract_reactions.py
"""

import os
import json
from datetime import datetime

# === Chemins de base en fonction de la structure du projet ===
# PROJET DATA MINING/
#   ├── data/openfda_drug_events/
#   ├── docs/
#   ├── logs/
#   └── scripts/extract_reactions.py

# Racine du projet = parent du dossier "scripts"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier contenant les JSON (produits par fda_fetch.py)
BASE_FOLDER = os.path.join(BASE_DIR, "data", "openfda_drug_events")

# Dossier docs/ et fichier de sortie pour les réactions uniques
DOCS_DIR = os.path.join(BASE_DIR, "docs")
OUTPUT_FILE = os.path.join(DOCS_DIR, "all_reactions.txt")

# Dossier de logs et fichier de log horodaté
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_extract_reactions_{timestamp}.txt")


def log(msg: str) -> None:
    """
    Affiche un message dans la console et l'ajoute dans le fichier de log.

    Args:
        msg: message à afficher/enregistrer.
    """
    print(msg)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        # On ne fait pas planter le script si l'écriture des logs échoue
        pass


all_reactions = set()

total_files = 0
valid_json_files = 0
total_reactions_found = 0

log("DEBUG: démarrage du script...\n")
log(f"DEBUG: dossier de données    : {BASE_FOLDER}")
log(f"DEBUG: fichier de log        : {LOG_FILE}")
log(f"DEBUG: fichier de sortie txt : {OUTPUT_FILE}\n")

for root, dirs, files in os.walk(BASE_FOLDER):
    for f in files:
        if not f.endswith(".json"):
            continue

        total_files += 1
        path = os.path.join(root, f)
        log(f"DEBUG: lecture fichier : {path}")

        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as file:
                data = json.load(file)

        except json.JSONDecodeError as e:
            log(f"ERREUR: JSON mal formé dans {path} : {e}")
            continue
        except Exception as e:
            log(f"ERREUR: ouverture de {path} : {e}")
            continue

        if not isinstance(data, dict):
            log(f"ATTENTION: contenu inattendu (pas un dict) dans {path}")
            continue

        valid_json_files += 1

        results = data.get("results")
        if not isinstance(results, list):
            log(f"ATTENTION: 'results' n'est pas une liste dans {path}")
            continue

        for r in results:
            patient = r.get("patient", {})
            reactions = patient.get("reaction", [])

            if not isinstance(reactions, list):
                log(f"ATTENTION: 'reaction' n'est pas une liste dans {path}")
                continue

            for react in reactions:
                if isinstance(react, dict):
                    term = react.get("reactionmeddrapt")
                    if term:
                        clean_term = term.strip()
                        all_reactions.add(clean_term)
                        total_reactions_found += 1
                else:
                    log(f"ATTENTION: élément non-dict dans 'reaction' : {react}")

log("\n===== RÉSUMÉ DEBUG =====")
log(f"- Fichiers JSON détectés      : {total_files}")
log(f"- Fichiers JSON valides       : {valid_json_files}")
log(f"- Réactions extraites (total) : {total_reactions_found}")
log(f"- Réactions uniques           : {len(all_reactions)}")

# Sauvegarde dans docs/all_reactions.txt
os.makedirs(DOCS_DIR, exist_ok=True)
with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
    for term in sorted(all_reactions):
        out.write(term + "\n")

log(f"\nOK: fichier généré -> {OUTPUT_FILE}")
log("OK: fin du script extract_reactions.py")
