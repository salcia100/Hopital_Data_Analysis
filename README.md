# fda_fetch.py — Téléchargeur massif de données OpenFDA (Drug Adverse Events)

Ce projet contient un script Python permettant de **télécharger en masse** les données publiques des événements indésirables liés aux médicaments (*Drug Adverse Events*) depuis  https://download.open.fda.gov/drug/event/

Les fichiers téléchargés contiennent les rapports anonymisés soumis à la FDA concernant des effets secondaires liés aux médicaments.

---

##  Fonctionnalités

-  Téléchargement automatique des datasets OpenFDA (années **2010 → 2025**)
-  Gestion des 4 trimestres : `q1`, `q2`, `q3`, `q4`
-  Gestion des fichiers multi-parties : `drug-event-0001-of-0042.json.zip`, `drug-event-0002-of-0042.json.zip`, etc.
-  Décompression automatique des `.zip` → `.json`
-  Empêchement du re-téléchargement des fichiers déjà présents
-  Organisation des données par année + dataset spécial `all_other`
-  Système de logs complet :
  - dossier `logs/`
  - **un fichier log unique par exécution**
-  Gestion d’erreurs robuste (try/except + logs)

---

##  Structure générée

Après exécution du script, on obtient :

openfda_drug_events/
2010/
2011/
...
2025/
all_other/

logs/
log_2025-02-12_17-32-55.txt
log_2025-02-12_18-04-12.txt
...

Chaque fichier `log_YYYY-MM-DD_HH-MM-SS.txt` correspond à une exécution du script.

# Script `extract_reactions.py`

## Objectif

Ce script parcourt les fichiers JSON FAERS / openFDA téléchargés dans le dossier
`data/openfda_drug_events/` et extrait tous les termes de réactions (`reactionmeddrapt`)
présents dans les dossiers d'années et de datasets spéciaux.

Il produit :

- une **liste unique** des réactions dans `docs/all_reactions.txt`
- un **fichier de log** d'exécution détaillé dans `logs/log_extract_reactions_<timestamp>.txt`

---

## Entrées

- Dossier `data/openfda_drug_events/` contenant les fichiers JSON, organisé par année
  (et éventuellement par sous-dossiers comme `all_other/`).
- Les fichiers doivent contenir une clé `results` avec des enregistrements conformes
  à la structure FAERS / openFDA.

---

## Sorties

- `docs/all_reactions.txt`  
  Fichier texte listant une réaction par ligne, triée par ordre alphabétique.

- `logs/log_extract_reactions_<timestamp>.txt`  
  Fichier de log contenant :
  - les noms des fichiers JSON parcourus
  - les erreurs de parsing possibles
  - les compteurs de fichiers traités et de réactions extraites


===== RÉSUMÉ DEBUG =====
- Fichiers JSON détectés      : 511
- Fichiers JSON valides       : 511
- Réactions extraites (total) : 17261436
- Réactions uniques           : 31621

OK: fichier généré -> all_reactions.txt
---