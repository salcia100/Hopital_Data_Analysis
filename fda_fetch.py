"""
Script pour télécharger en masse les fichiers d'événements indésirables liés aux médicaments
(drug adverse events) depuis openFDA : https://download.open.fda.gov/drug/event

Fonctionnalités :
- Parcourt les années configurées (2010–2025) et les 4 trimestres (q1 à q4)
- Gère les fichiers multi-parties de type `drug-event-0001-of-0042.json.zip`
- Télécharge les fichiers .zip, les extrait en .json, puis supprime les archives
- Évite de re-télécharger les JSON déjà présents
- Gère aussi un dataset spécial "all_other"
- Enregistre les logs dans un fichier dédié par exécution dans le dossier `logs/`

Sortie :
- Dossier `data/openfda_drug_events/<année>/` contenant les fichiers JSON
- Dossier `data/openfda_drug_events/all_other/` pour les données spéciales
- Dossier `logs/` contenant les fichiers de log

Usage :
    python fda_fetch.py
"""

import os
import requests
import zipfile
from tqdm import tqdm
import traceback
from typing import List
from datetime import datetime

# URL racine des données openFDA pour les événements liés aux médicaments
BASE_URL: str = "https://download.open.fda.gov/drug/event"

# Années à traiter (inclus : 2010 à 2025)
YEARS: List[int] = list(range(2010, 2026))

# Collections spéciales à traiter en plus des années
SPECIAL: List[str] = ["all_other"]

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))

# Dossier de sortie racine pour les données téléchargées
OUTPUT_DIR: str = os.path.join(BASE_DIR, "data", "openfda_drug_events")

# Dossier de logs
LOG_DIR: str = os.path.join(BASE_DIR, "logs")

# création des dossiers racine si besoin
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# Fichier de log propre à chaque exécution (timestamp)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE: str = os.path.join(LOG_DIR, f"log_{timestamp}.txt")


def log(msg: str) -> None:
    """
    Affiche un message dans la console (flush) et l'ajoute au fichier de log courant.

    Args:
        msg: Texte du message à afficher/enregistrer.
    """
    # Affichage console
    print(msg, flush=True)

    # Écriture dans le fichier de log
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        # On évite de faire planter le script si jamais l'écriture du log échoue
        pass


def download_file(url: str, dest_path: str) -> bool:
    """
    Télécharge un fichier depuis `url` vers `dest_path` avec une barre de progression.

    Args:
        url: URL complète du fichier à télécharger.
        dest_path: Chemin local où sauvegarder le fichier téléchargé.

    Returns:
        True si le téléchargement a réussi (HTTP 200), False sinon.
    """
    log(f"[download_file] {url}")
    try:
        response = requests.get(url, stream=True, timeout=30)
        if response.status_code == 200:
            total = int(response.headers.get("content-length", 0) or 0)

            # Téléchargement avec barre de progression
            with open(dest_path, "wb") as f, tqdm(
                total=total,
                unit="B",
                unit_scale=True,
                desc=os.path.basename(dest_path),
            ) as bar:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        bar.update(len(chunk))
            return True

        log(f"[download_file] HTTP {response.status_code} pour {url}")
        return False

    except Exception as e:
        log(f"[download_file] ERROR: {e}")
        log(traceback.format_exc())
        return False


def unzip_and_remove(zip_path: str, extract_folder: str) -> None:
    """
    Décompresse un fichier ZIP dans `extract_folder`, puis supprime le ZIP.

    Args:
        zip_path: Chemin vers le fichier .zip à extraire.
        extract_folder: Dossier dans lequel extraire le contenu du zip.
    """
    try:
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(extract_folder)
        os.remove(zip_path)
        log(f"[unzip_and_remove] Extracted and removed: {zip_path}")
    except Exception as e:
        log(f"[unzip_and_remove] ERROR: {e}")
        log(traceback.format_exc())


def try_parts(url_prefix: str, folder: str) -> None:
    """
    Télécharge toutes les parties d'un dataset `drug-event` pour un préfixe donné.

    Le serveur openFDA peut découper les fichiers volumineux en plusieurs parties, par exemple :
        {url_prefix}-0001-of-0042.json.zip
        {url_prefix}-0002-of-0042.json.zip
        ...
        {url_prefix}-00NN-of-0042.json.zip

    Cette fonction :
    - Incrémente le numéro de partie (0001, 0002, ...) tant qu'il existe des fichiers
    - Évite de re-télécharger ou ré-extraire les JSON déjà présents dans `folder`
    - S'arrête dès qu'aucun nouveau fichier n'est trouvé pour la partie courante

    Args:
        url_prefix: Préfixe d'URL sans la partie `-0001-of-0001.json.zip`.
        folder: Dossier local de destination pour les fichiers JSON.
    """
    part = 1
    while True:
        part_str = f"{part:04d}"
        url_base = f"{url_prefix}-{part_str}-of-"

        # Si un JSON correspondant à cette partie existe déjà, on saute les requêtes réseau
        existing = [
            f
            for f in os.listdir(folder)
            if f.startswith(f"drug-event-{part_str}") and f.endswith(".json")
        ]
        if existing:
            log(f"[try_parts] Already extracted part {part_str}, skipping network calls.")
            part += 1
            continue

        success = False

        # On "devine" le nombre total de parties : 000X-of-000Y, Y varie de part à 49
        for total_guess in range(part, 50):
            total_str = f"{total_guess:04d}"
            full_url = f"{url_base}{total_str}.json.zip"

            dest_zip = os.path.join(folder, os.path.basename(full_url))
            dest_json = dest_zip.replace(".zip", "")

            # Si le JSON final existe déjà, pas besoin de re-télécharger
            if os.path.exists(dest_json):
                log(f"[try_parts] JSON already exists: {dest_json}, skipping.")
                success = True
                break

            # Vérification de l'existence du fichier avec une requête HEAD
            try:
                r = requests.head(full_url, timeout=15)
                log(f"[try_parts] HEAD {full_url} status={r.status_code}")
            except Exception:
                # En cas d'erreur réseau ponctuelle, on essaie le total suivant
                continue

            if r.status_code == 200:
                # Téléchargement → décompression → suppression du zip
                if download_file(full_url, dest_zip):
                    unzip_and_remove(dest_zip, folder)
                success = True
                break

        if not success:
            # Aucune variante trouvée pour cette partie : on considère qu'il n'y en a plus
            log(f"[try_parts] No more parts for prefix: {url_prefix}")
            break

        part += 1


def process_year(year: int) -> None:
    """
    Traite une année donnée :
    - Crée le dossier de sortie pour l'année si nécessaire
    - Parcourt les 4 trimestres (q1, q2, q3, q4)
    - Vérifie si les données existent en un seul fichier ou en plusieurs parties
    - Appelle `try_parts` pour télécharger tous les segments disponibles

    Args:
        year: Année à traiter (exemple : 2010).
    """
    log(f"[process_year] Start year {year}")
    folder = os.path.join(OUTPUT_DIR, str(year))
    os.makedirs(folder, exist_ok=True)

    for q in ["q1", "q2", "q3", "q4"]:
        url_prefix = f"{BASE_URL}/{year}{q}/drug-event"

        # Si un fichier unique (0001-of-0001.json) existe déjà, on considère que le trimestre est complet
        single_json = os.path.join(folder, "drug-event-0001-of-0001.json")
        if os.path.exists(single_json):
            log(f"[process_year] Single-file quarter already downloaded: {year}{q}")
            continue

        test_url = f"{url_prefix}-0001-of-0001.json.zip"

        # HEAD pour vérifier l'existence de la première partie
        try:
            r = requests.head(test_url, timeout=10)
            log(f"[process_year] HEAD {test_url} status={r.status_code}")
        except Exception:
            # En cas d'erreur réseau, on passe simplement au trimestre suivant
            continue

        if r.status_code == 404:
            # Pas de données pour ce trimestre
            continue

        # S'il existe au moins une première partie, on tente de télécharger toutes les parties
        try_parts(url_prefix, folder)


def process_special() -> None:
    """
    Traite les collections spéciales définies dans `SPECIAL`
    (par exemple : 'all_other').

    Pour chaque nom dans `SPECIAL` :
    - Crée un dossier dédié sous `OUTPUT_DIR`
    - Télécharge toutes les parties `drug-event` associées à ce nom
    """
    for name in SPECIAL:
        log(f"[process_special] Start special dataset: {name}")
        folder = os.path.join(OUTPUT_DIR, name)
        os.makedirs(folder, exist_ok=True)

        url_prefix = f"{BASE_URL}/{name}/drug-event"
        try_parts(url_prefix, folder)


if __name__ == "__main__":
    log("=== Début de l'exécution ===")
    log(f"Log file: {LOG_FILE}")

    # Traitement de toutes les années configurées
    for year in YEARS:
        process_year(year)

    # Traitement des datasets spéciaux
    process_special()

    log("=== Fin de l'exécution ===")
