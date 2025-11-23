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


## ===== RÉSUMÉ DEBUG =====
- Fichiers JSON détectés      : 511
- Fichiers JSON valides       : 511
- Réactions extraites (total) : 17261436
- Réactions uniques           : 31621

OK: fichier généré -> all_reactions.txt
---

# Script faers_dataset_cleaning.py — Nettoyage et construction du dataset FAERS

Ce script transforme les fichiers JSON bruts (téléchargés depuis OpenFDA grâce au script fda_fetch.py) en un dataset exploitable au format CSV, nettoyé et structuré.

Il permet d’obtenir un fichier final propre, utilisable directement pour l’analyse, la data science ou le machine learning.

## Fonctionnalités

Parcours récursif de tous les fichiers JSON FAERS dans : data/openfda_drug_events/

Extraction :
  -informations patient : âge, sexe, poids…
  -réactions : réaction principale + liste complète
  -médicament principal (suspect si possible)
  -métadonnées du rapport FAERS : dates, sérieux, identifiants…

Nettoyage :
  -suppression des enregistrements incomplets :
    -sans réaction principale
    -sans nom de médicament
  -conversion des dates (YYYYMMDD → datetime standard)
  -normalisation des âges

## Export clair et propre : data/dataset_clean_faers_simple.csv

Ce CSV contient :
  Champ	Description
  report_id	identifiant du rapport FAERS
  age	âge du patient (nombre)
  sex	sexe du patient
  main_reaction	réaction principale
  all_reactions	liste de toutes les réactions
  drug_name	médicament suspect
  drug_indication	indication du médicament
  drug_route	voie d’administration
  date	date reçue par la FDA

## ===== RÉSUMÉ DEBUG =====

Dossier utilisé : data/openfda_drug_events
Nombre de fichiers JSON trouvés : 511
Nombre total d’enregistrements extraits : 5753966
Nombre final d’enregistrements : 5753966

Export CSV terminé : data/dataset_clean_faers_simple.csv
---

## Script faers_add_service_labels.py Annotation automatique des services cliniques pour les rapports FAERS

Ce script permet d’annoter automatiquement les rapports FAERS (issus d’OpenFDA) avec un service clinique pertinent, en se basant sur la réaction principale, l’indication thérapeutique et le nom du médicament.

Il s’agit de la quatrième étape du pipeline FAERS, après :
  fda_fetch.py : téléchargement massif des données
  extract_reactions.py : extraction des termes MedDRA
  faers_dataset_cleaning.py : construction du dataset propre

## Objectif
Attribuer à chaque enregistrement FAERS un service clinique parmi les spécialités suivantes :
  cardiologie
  pneumologie
  gastro_hepatologie
  nephrologie
  hematologie
  dermatologie
  neurologie
  psychiatrie
  endocrinologie
  gyneco_obstetrique
  oncologie
  infectiologie

Le script produit deux datasets (annotés / non annotés) ainsi qu’un fichier de logs horodaté.

## Principe de fonctionnement
Le script applique plusieurs niveaux de règles pour inférer le service clinique :
  Correspondance exacte: Certaines réactions sont directement associées à un service clinique.
  Correspondance par mots-clés: 
    -Chaque service possède une liste de mots-clés.
    -Un ordre de priorité permet d’éviter les conflits.
  Correspondance par indication thérapeutique: Exemple : "DIABETES MELLITUS" correspond à endocrinologie.
  Correspondance par nom de médicament: Exemple : "INSULIN" correspond à endocrinologie.
  Si aucune règle ne correspond, le service reste non défini.

## Entrée
Le script lit le fichier CSV nettoyé produit par faers_dataset_cleaning.py : data/dataset_clean_faers_simple.csv
Ce fichier contient notamment :report_id ,main_reaction ,all_reactions ,drug_name ,drug_indication ,date et autres champs FAERS nettoyés

## Sorties
data/dataset_faers_labeled_service.csv: Lignes pour lesquelles un service clinique a été identifié.

data/dataset_faers_unlabeled.csv: Lignes pour lesquelles aucun service n’a pu être déterminé.

logs/log_add_service_labels_YYYY-MM-DD_HH-MM-SS.txt
Fichier log contenant :les chemins d’entrée et de sortie, le nombre de lignes annotées et non annotées, la répartition par service, les erreurs éventuelles

=== Début faers_add_service_labels ===
Nombre de lignes initiales : 5753966
Annotation des lignes avec un service...
Lignes annotées (service non nul)   : 2147620
Lignes non annotées (service NaN)   : 3606346
Répartition par service :
  - cardiologie          : 275634
  - dermatologie         : 285828
  - endocrinologie       : 135855
  - gastro_hepatologie   : 298904
  - gyneco_obstetrique   : 66890
  - hematologie          : 89247
  - infectiologie        : 140052
  - nephrologie          : 74438
  - neurologie           : 190016
  - oncologie            : 346810
  - pneumologie          : 165789
  - psychiatrie          : 78157
 Export df_labeled   ->\data\dataset_faers_labeled_service.csv
 Export df_unlabeled ->\data\dataset_faers_unlabeled.csv
=== FIN faers_add_service_labels ===
---