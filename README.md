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
# Script `pharma_apriori.py` — Extraction de règles d'association entre médicaments

Ce script applique l'algorithme **Apriori** sur les données FAERS nettoyées pour découvrir des **règles d'association** entre médicaments (co-prescriptions fréquentes).

---

## Objectif

Identifier les associations fréquentes entre médicaments dans les rapports FAERS, du type :

> **Si un patient prend le médicament A, il prend aussi souvent le médicament B**

Ces règles d'association peuvent révéler :
- Des **co-prescriptions courantes** (ex: antihypertenseur + diurétique)
- Des **polythérapies typiques** (ex: chimiothérapies combinées)
- Des **interactions médicamenteuses potentielles**

---

## Principe de fonctionnement

Le script utilise l'algorithme **Apriori** (via la bibliothèque `mlxtend`) pour :

1. **Filtrer les médicaments fréquents** (apparaissant au moins `MIN_DRUG_COUNT` fois)
2. **Construire des transactions** (paniers de médicaments par `report_id`)
3. **Supprimer les doublons** dans chaque transaction
4. **Encoder en matrice one-hot** (format requis pour Apriori)
5. **Extraire les itemsets fréquents** (combinaisons de médicaments apparaissant ensemble)
6. **Générer les règles d'association** avec métriques : support, confidence, lift

---

## Entrée

Le script lit le fichier CSV nettoyé produit par `faers_dataset_cleaning.py` :

```
data/dataset_clean_faers_simple.csv
```

Ce fichier contient notamment :
- `report_id` : identifiant unique du rapport FAERS
- `drug_name` ou `medicinalproduct` : nom du médicament
- autres champs FAERS (réactions, dates, patient, etc.)

---

## Paramètres configurables

Les paramètres suivants sont définis en début de script et peuvent être ajustés :

```python
MIN_DRUG_COUNT = 50        # Médicament doit apparaître au moins 50 fois
MAX_TRANSACTIONS = 50000   # Max transactions pour limiter la RAM
MIN_SUPPORT = 0.0005       # Support minimum (~25 occurrences sur 50 000)
MIN_CONFIDENCE = 0.1       # Confidence minimum (10%)
```

### Recommandations d'ajustement :

- **Si aucune règle n'est trouvée** : baisser `MIN_SUPPORT` ou `MIN_CONFIDENCE`
- **Si trop de règles** : augmenter `MIN_SUPPORT` ou `MIN_CONFIDENCE`
- **Si RAM insuffisante** : réduire `MAX_TRANSACTIONS`
- **Si trop de médicaments rares** : augmenter `MIN_DRUG_COUNT`

---

## Exemple de résultat

```
==== RÉSUMÉ DEBUG =====
- Transactions analysées      : 745
- Itemsets fréquents          : 1145
- Règles d'association        : 936
- Support minimum             : 0.0005
- Confidence minimum          : 0.1

DEBUG: apercu des meilleures regles :
  - YASMIN => YAZ
    Support: 0.0013, Confidence: 1.0000, Lift: 745.0000
  - LACOSAMIDE. => TOPAMAX
    Support: 0.0013, Confidence: 1.0000, Lift: 372.5000
  - CRIZALK => CRIZOTINIB
    Support: 0.0027, Confidence: 1.0000, Lift: 372.5000
  - CRIZOTINIB => CRIZALK
    Support: 0.0027, Confidence: 1.0000, Lift: 372.5000
  - LAMIVUDINE. => LAMIVUDINE
    Support: 0.0013, Confidence: 1.0000, Lift: 248.3333

OK: fin du script pharma_apriori.py
```
---
# Script `clustering_medicaments.py` — Clustering des médicaments par profil d'utilisation

Ce script applique l'algorithme **KMeans** sur les données FAERS nettoyées pour regrouper les médicaments selon leurs **profils d'utilisation**.

Il s'agit de la **sixième étape** du pipeline FAERS, après :
- `fda_fetch.py` : téléchargement massif des données
- `extract_reactions.py` : extraction des termes MedDRA
- `faers_dataset_cleaning.py` : construction du dataset propre
- `faers_add_service_labels.py` : annotation des services cliniques
- `pharma_apriori.py` : extraction de règles d'association

---

## Objectif

Identifier des **groupes de médicaments** ayant des comportements similaires en termes de :
- **Fréquence d'utilisation** (nombre de rapports)
- **Durée moyenne de traitement**
- **Saisonnalité** (jour moyen de la semaine)

Ces clusters peuvent révéler :
- Des **classes thérapeutiques** similaires
- Des **profils de prescription** distincts (aigu vs chronique)
- Des **patterns temporels** d'utilisation

---

## Principe de fonctionnement

Le script utilise l'algorithme **KMeans** (via `scikit-learn`) pour :

1. **Extraire des features par médicament** :
   - `frequency` : nombre total de rapports mentionnant ce médicament
   - `mean_duration` : durée moyenne de traitement (en jours)
   - `mean_dow` : jour moyen de la semaine (0=lundi, 6=dimanche)

2. **Normaliser les features** avec StandardScaler (moyenne=0, écart-type=1)

3. **Appliquer KMeans** pour regrouper les médicaments en N clusters

4. **Analyser les clusters** : statistiques moyennes par groupe

---

## Entrée

Le script lit le fichier CSV nettoyé produit par `faers_dataset_cleaning.py` :

```
data/dataset_clean_faers_simple.csv
```

Ce fichier doit contenir :
- `report_id` : identifiant unique du rapport FAERS
- `drug_name` ou `medicinalproduct` : nom du médicament
- `date` ou `drug_startdate` : date du rapport (pour saisonnalité)
- `drug_startdate` et `drug_enddate` (optionnel) : pour calculer la durée

---

## Sorties

### 1. Fichier CSV des clusters

```
data/clustering_medicaments.csv
```
### 2. Fichier de log horodaté

```
logs/log_clustering_medicaments_YYYY-MM-DD_HH-MM-SS.log
```

Fichier log contenant :
- Les chemins d'entrée et de sortie
- Le nombre de médicaments et lignes analysées
- Les statistiques des features (min/max)
- La distribution des clusters
- Les statistiques moyennes par cluster
- Les top médicaments par cluster
- Les erreurs éventuelles

---

## Exemple de résultat

```
==== RESUME DEBUG =====
- Lignes analysees            : 5753966
- Medicaments uniques         : 67520
- Nombre de clusters          : 3
- Features utilisees          : frequency, mean_duration, mean_dow
- Inertie du modele           : 78172.71

DEBUG: apercu des medicaments par cluster :

  Cluster 0 - Top 3 medicaments :
    - NIASPAN
      Frequence: 5262.0, Duree: 0.00j, Jour: 4.54
    - LATISSE 0.03%
      Frequence: 1874.0, Duree: 0.00j, Jour: 4.37
    - ORTHO EVRA
      Frequence: 1833.0, Duree: 0.00j, Jour: 5.40

  Cluster 1 - Top 3 medicaments :
    - HUMIRA
      Frequence: 275112.0, Duree: 0.00j, Jour: 2.25
    - ENBREL
      Frequence: 138724.0, Duree: 0.00j, Jour: 2.15
    - REVLIMID
      Frequence: 105468.0, Duree: 0.00j, Jour: 2.03

  Cluster 2 - Top 3 medicaments :
    - TAXOTERE
      Frequence: 5849.0, Duree: 0.00j, Jour: 1.13
    - LUPKYNIS
      Frequence: 2896.0, Duree: 0.00j, Jour: 1.35
    - NUTROPIN AQ
      Frequence: 1812.0, Duree: 0.00j, Jour: 1.42

OK: fin du script clustering_medicaments.py
```
---
# pharma_descriptive.py — Statistiques descriptives sur les médicaments (FAERS / OpenFDA)

Ce script réalise une **analyse descriptive** des données FAERS (FDA Adverse Event Reporting System)
issues d’OpenFDA, à partir d’un dataset nettoyé au format CSV.

Il permet d’obtenir une première vision globale de l’utilisation des médicaments
mentionnés dans les rapports d’événements indésirables.

---

## Objectif

Fournir des **indicateurs statistiques simples et exploitables** sur les médicaments :
- Identifier les **médicaments les plus fréquemment rapportés**
- Analyser la **consommation journalière** des médicaments au fil du temps

Ce script constitue une **étape exploratoire** du pipeline FAERS, utile avant :
- l’extraction de règles d’association
- le clustering
- les analyses temporelles avancées

---

## Fonctionnalités

- Chargement du dataset FAERS nettoyé
- Détection automatique :
  - de la colonne médicament (`drug_name` ou `medicinalproduct`)
  - de la colonne date (`date` ou `drug_startdate`)
- Conversion et validation des dates
- Calcul du **Top 20 des médicaments** les plus fréquents
- Agrégation de la **consommation journalière par médicament**
- Export des résultats au format CSV
- Génération d’un **log détaillé horodaté** pour chaque exécution

---

## Entrée

Le script lit le fichier CSV produit par `faers_dataset_cleaning.py` :

---
## Sorties

### Top 20 des médicaments

Fichier :data/top_drugs.csv
### Consommation journalière par médicament

Fichier :data/daily_usage.csv
### Logs d’exécution

Fichier :logs/log_pharma_descriptive_YYYY-MM-DD_HH-MM-SS.log

---
## Exemple de résumé affiché
DEBUG: calcul du Top 20 des médicaments...
OK: Top 20 médicaments sauvegardé -> c:\projets\Projet data mining\data\top_drugs.csv
DEBUG: aperçu Top 5 médicaments :
  - HUMIRA : 275112
  - ENBREL : 138724
  - REVLIMID : 105468
  - DUPIXENT : 94947
  - TYSABRI : 62241

DEBUG: calcul de la consommation journalière par médicament...
OK: consommation journalière sauvegardée -> c:\projets\Projet data mining\data\daily_usage.csv

===== RÉSUMÉ DEBUG =====
- Nombre total de lignes analysées : 5753966
- Médicaments distincts           : 67520
- Jours distincts                 : 6888
- Top médicaments exportés        : 20

OK: fin du script pharma_descriptive.py

--- 
# pharma_forecast.py — Prévision des rapports FAERS

## Description
Le script `pharma_forecast.py` permet de réaliser une **prévision simple** du nombre
quotidien de rapports FAERS associés à un médicament donné.

Il s’appuie sur une **régression linéaire** afin d’estimer l’évolution future
du nombre de déclarations sur une période définie (par défaut : 30 jours).

Ce script est destiné à une **analyse exploratoire** et constitue une base
avant l’utilisation de modèles de prévision plus avancés.

---

## Données d’entrée

Le script utilise le fichier :data/dataset_clean_faers_simple.csv
## Fonctionnalités

- Chargement du dataset FAERS nettoyé
- Filtrage par médicament cible
- Agrégation du nombre de rapports par jour
- Entraînement d’un modèle de régression linéaire
- Prévision du nombre de rapports sur N jours futurs
- Export des résultats en CSV
- Génération de logs détaillés
- Génération automatique d’un graphique des prévisions

---
## Exemple de résumé affiché
DEBUG: chargement du dataset FAERS...
OK: 5753966 lignes chargées

DEBUG: détection des colonnes...
OK: colonne médicament détectée : 'drug_name'
OK: colonne date détectée : 'date'

DEBUG: préparation des données...
OK: 4151 lignes pour le médicament PARACETAMOL
OK: série temporelle construite (5332 jours)

DEBUG: entraînement du modèle de régression linéaire...
OK: modèle entraîné

DEBUG: génération de la prévision...
OK: fichier de prévision généré -> c:\projets\Projet data mining\data\pharma_forecast_PARACETAMOL.csv

===== RÉSUMÉ DEBUG =====
- Médicament analysé       : PARACETAMOL
- Jours historiques        : 5332
- Jours prévus             : 30
- Moyenne prédite (jour)   : 1.88

DEBUG: aperçu des premières prédictions :
  - 2021-09-22 : 1.88
  - 2021-09-23 : 1.88
  - 2021-09-24 : 1.88
  - 2021-09-25 : 1.88
  - 2021-09-26 : 1.88

OK: fin du script pharma_forecast.py

---


