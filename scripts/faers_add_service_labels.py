"""
Annotation des rapports FAERS avec un service clinique

Ce script :
- lit le dataset propre généré par faers_dataset_cleaning.py
  (data/dataset_clean_faers_simple.csv)
- ajoute une colonne `service` pour certains cas "100 % sûrs"
  en fonction de :
    * main_reaction
    * drug_indication
    * drug_name
- sépare ensuite :
    * df_labeled   : cas avec service connu
    * df_unlabeled : cas sans service

Sorties :
- data/dataset_faers_labeled_service.csv
- data/dataset_faers_unlabeled.csv
- logs/log_add_service_labels_<timestamp>.txt

Usage :
    python scripts/faers_add_service_labels.py
"""

import os
from datetime import datetime
from typing import Optional, Dict, List

import pandas as pd

# ---------------------------------
# 0) Chemins de base du projet
# ---------------------------------

# On suppose que ce script est dans scripts/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INPUT_CSV = os.path.join(BASE_DIR, "data", "dataset_clean_faers_simple.csv")
OUTPUT_LABELED = os.path.join(BASE_DIR, "data", "dataset_faers_labeled_service.csv")
OUTPUT_UNLABELED = os.path.join(BASE_DIR, "data", "dataset_faers_unlabeled.csv")

LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
LOG_FILE = os.path.join(LOG_DIR, f"log_add_service_labels_{timestamp}.txt")


# ---------------------------------
# 1) Logging simple
# ---------------------------------

def log(msg: str) -> None:
    """Affiche un message et l’enregistre dans un fichier de log."""
    print(msg)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        # On ne casse pas le script si le log échoue
        pass


log("=== DÉBUT faers_add_service_labels ===")
log(f"Fichier d’entrée  : {INPUT_CSV}")
log(f"Fichier labeled   : {OUTPUT_LABELED}")
log(f"Fichier unlabeled : {OUTPUT_UNLABELED}")
log(f"Fichier log       : {LOG_FILE}")
log("")


# ---------------------------------
# 2) Règles d’annotation
# ---------------------------------
# On combine :
#  - des correspondances EXACTES pour quelques termes bien identifiés
#  - des règles par MOTS-CLÉS par grand service clinique

REACTION_TO_SERVICE: Dict[str, str] = {
    # Endocrino
    "11-BETA-HYDROXYLASE DEFICIENCY": "endocrinologie",
    "11-DEOXYCORTICOSTERONE INCREASED": "endocrinologie",
    "17-HYDROXYPROGESTERONE INCREASED": "endocrinologie",
    "17-HYDROXYPROGESTERONE DECREASED": "endocrinologie",
    "17-ALPHA-HYDROXYLASE DEFICIENCY": "endocrinologie",
    "21-HYDROXYLASE DEFICIENCY": "endocrinologie",
    # Gynéco / obstétrique
    "ABORTION SPONTANEOUS": "gyneco_obstetrique",
    "ABORTION INDUCED": "gyneco_obstetrique",
    "ABORTION THREATENED": "gyneco_obstetrique",
    "ABORTION COMPLETE": "gyneco_obstetrique",
    "ABORTION INCOMPLETE": "gyneco_obstetrique",
    "ABORTED PREGNANCY": "gyneco_obstetrique",
    "ABNORMAL LABOUR": "gyneco_obstetrique",
    "ABNORMAL LABOUR AFFECTING FOETUS": "gyneco_obstetrique",
    # Gastro / hépato
    "ABDOMINAL PAIN": "gastro_hepatologie",
    "ABDOMINAL PAIN LOWER": "gastro_hepatologie",
    "ABDOMINAL PAIN UPPER": "gastro_hepatologie",
    "ABDOMINAL SEPSIS": "gastro_hepatologie",
    "ACUTE HEPATIC FAILURE": "gastro_hepatologie",
    "PANCREATITIS": "gastro_hepatologie",
    "ALCOHOLIC PANCREATITIS": "gastro_hepatologie",
    "ALCOHOLIC LIVER DISEASE": "gastro_hepatologie",
    # Endocrino / nutrition
    "ABDOMINAL OBESITY": "endocrinologie",
    "OBESITY": "endocrinologie",
    # Infectiologie
    "ABSCESS": "infectiologie",
    "ABDOMINAL ABSCESS": "infectiologie",
    "ABSCESS LIMB": "infectiologie",
    "ABSCESS SOFT TISSUE": "infectiologie",
    "ABSCESS ORAL": "infectiologie",
    # Cardio
    "ACUTE MYOCARDIAL INFARCTION": "cardiologie",
    "MYOCARDIAL INFARCTION": "cardiologie",
    "ACUTE CORONARY SYNDROME": "cardiologie",
    "ANGINA PECTORIS": "cardiologie",
    "ANGINA UNSTABLE": "cardiologie",
    "HEART FAILURE": "cardiologie",
    "ACUTE LEFT VENTRICULAR FAILURE": "cardiologie",
    "ACUTE RIGHT VENTRICULAR FAILURE": "cardiologie",
    "CARDIAC ARREST": "cardiologie",
    "ARRHYTHMIA": "cardiologie",
    "ATRIAL FIBRILLATION": "cardiologie",
    "ATRIAL FLUTTER": "cardiologie",
    # Pneumo
    "ACUTE RESPIRATORY DISTRESS SYNDROME": "pneumologie",
    "ACUTE RESPIRATORY FAILURE": "pneumologie",
    "ASTHMA": "pneumologie",
    "ASTHMA EXERCISE INDUCED": "pneumologie",
    "ASTHMA LATE ONSET": "pneumologie",
    "PNEUMONIA": "pneumologie",
    "ACUTE PULMONARY OEDEMA": "pneumologie",
    # Neuro
    "EPILEPSY": "neurologie",
    "SEIZURE": "neurologie",
    "ATONIC SEIZURES": "neurologie",
    "HEADACHE": "neurologie",
    "MIGRAINE": "neurologie",
    "STROKE": "neurologie",
    "CEREBROVASCULAR ACCIDENT": "neurologie",
    # Hémato
    "ANAEMIA": "hematologie",
    "ANAEMIA HAEMOLYTIC AUTOIMMUNE": "hematologie",
    "THROMBOCYTOPENIA": "hematologie",
    "NEUTROPENIA": "hematologie",
    "PANCYTOPENIA": "hematologie",
    "LEUKAEMIA": "hematologie",
    "ACUTE MYELOID LEUKAEMIA": "hematologie",
    "LYMPHOMA": "hematologie",
    # Dermato
    "RASH": "dermatologie",
    "URTICARIA": "dermatologie",
    "PRURITUS": "dermatologie",
    "ALOPECIA": "dermatologie",
    "ALOPECIA AREATA": "dermatologie",
    "DERMATITIS": "dermatologie",
    "ECZEMA": "dermatologie",
    "ERYTHEMA": "dermatologie",
    "PSORIASIS": "dermatologie",
    # Psy
    "DEPRESSION": "psychiatrie",
    "AGITATED DEPRESSION": "psychiatrie",
    "ANXIETY": "psychiatrie",
    "ANXIETY DISORDER": "psychiatrie",
    "PSYCHOSIS": "psychiatrie",
    "ACUTE PSYCHOSIS": "psychiatrie",
    "HALLUCINATION": "psychiatrie",
    "INSOMNIA": "psychiatrie",
    "SUICIDAL IDEATION": "psychiatrie",
    # Endocrino
    "DIABETES MELLITUS": "endocrinologie",
    "DIABETES MELLITUS TYPE 2": "endocrinologie",
    "HYPERGLYCAEMIA": "endocrinologie",
    "HYPOGLYCAEMIA": "endocrinologie",
    "THYROID DISORDER": "endocrinologie",
    "HYPERTHYROIDISM": "endocrinologie",
    "HYPOTHYROIDISM": "endocrinologie",
    # Onco
    "CARCINOMA": "oncologie",
    "BREAST CANCER": "oncologie",
    "LUNG CANCER": "oncologie",
    "PANCREATIC CARCINOMA": "oncologie",
}

REACTION_KEYWORDS_BY_SERVICE: Dict[str, List[str]] = {
    "cardiologie": [
        "MYOCARD", "CORONARY", "ANGINA", "INFARCTION",
        "ARRHYTHMIA", "ATRIAL", "VENTRICULAR",
        "HYPERTENSION", "HEART FAILURE",
        "CARDIAC", "AORTIC", "BLOOD PRESSURE"
    ],
    "pneumologie": [
        "ASTHMA", "BRONCH", "PNEUMONIA",
        "RESPIRATORY FAILURE", "RESPIRATORY DISTRESS",
        "PULMONARY OEDEMA", "LUNG", "COPD"
    ],
    "gastro_hepatologie": [
        "ABDOMINAL PAIN", "ABDOMINAL DISCOMFORT",
        "NAUSEA", "VOMITING", "DIARRHOEA", "DIARRHEA",
        "PANCREATITIS", "HEPATITIS", "HEPATIC FAILURE",
        "LIVER", "BILIARY", "CHOLECYST", "BILE",
        "BILIRUBIN", "COLITIS", "GASTRITIS", "INTESTINAL",
        "ASCITES"
    ],
    "nephrologie": [
        "CREATININE", "RENAL FAILURE", "RENAL IMPAIRMENT",
        "KIDNEY", "NEPHRITIS", "PROTEINURIA",
        "HAEMATURIA", "HEMATURIA", "GLOMERULAR",
        "NEPHROPATHY", "DIALYSIS"
    ],
    "hematologie": [
        "ANAEMIA", "ANEMIA", "THROMBOCYTOPENIA",
        "NEUTROPENIA", "PANCYTOPENIA",
        "LEUKAEMIA", "LEUKEMIA", "LYMPHOMA",
        "BONE MARROW"
    ],
    "dermatologie": [
        "RASH", "URTICARIA", "PRURITUS",
        "ALOPECIA", "DERMATITIS", "ECZEMA",
        "ERYTHEMA", "PSORIASIS", "SKIN"
    ],
    "neurologie": [
        "SEIZURE", "EPILEPSY", "EPILEPTIC",
        "NEUROPATHY", "PARESTHESIA", "PARAESTHESIA",
        "ATAXIA", "ENCEPHALOPATHY", "COMA",
        "HEADACHE", "MIGRAINE", "NEURALGIA",
        "STROKE", "CEREBROVASCULAR ACCIDENT"
    ],
    "psychiatrie": [
        "DEPRESSION", "DEPRESSIVE", "ANXIETY",
        "PSYCHOSIS", "BIPOLAR", "SCHIZOPHRENIA",
        "AGITATION", "SUICIDAL", "INSOMNIA",
        "HALLUCINATION", "PERSONALITY DISORDER"
    ],
    "endocrinologie": [
        "DIABETES", "HYPERGLYCAEMIA", "HYPERGLYCEMIA",
        "HYPOGLYCAEMIA", "HYPOGLYCEMIA",
        "THYROID", "CORTISOL", "ADRENAL",
        "HYPERPARATHYROIDISM", "CUSHING",
        "ACROMEGALY", "OBESITY", "HYPERLIPIDAEMIA",
        "HYPERLIPIDEMIA"
    ],
    "gyneco_obstetrique": [
        "PREGNANCY", "ABORTION", "FOETUS", "FETUS",
        "UTERI", "UTERINE", "PLACENTA", "AMNIOTIC",
        "LABOUR", "LABOR", "OBSTETRIC", "VAGINAL",
        "MENORRHAGIA", "AMENORRHOEA", "AMENORRHEA"
    ],
    "infectiologie": [
        "INFECTION", "SEPSIS", "SEPTIC",
        "BACTERAEMIA", "BACTEREMIA",
        "VIRAL", "BACTERIAL", "FUNGAL",
        "PARASITIC", "TEST POSITIVE", "PNEUMONIA"
    ],
    "oncologie": [
        "CARCINOMA", "NEOPLASM", "CANCER",
        "METASTATIC", "SARCOMA", "MALIGNANT",
        "TUMOUR", "TUMOR"
    ],
}

SERVICE_PRIORITY: List[str] = [
    "cardiologie",
    "pneumologie",
    "gastro_hepatologie",
    "nephrologie",
    "hematologie",
    "dermatologie",
    "neurologie",
    "psychiatrie",
    "endocrinologie",
    "gyneco_obstetrique",
    "oncologie",
    "infectiologie",  # en dernier car très général
]

INDICATION_TO_SERVICE = {
    "HYPERTENSION": "cardiologie",
    "HEART FAILURE": "cardiologie",
    "DIABETES MELLITUS": "endocrinologie",
    "TYPE 2 DIABETES": "endocrinologie",
    "ASTHMA": "pneumologie",
    "COPD": "pneumologie",
    "EPILEPSY": "neurologie",
    "CANCER": "oncologie",
    "CARCINOMA": "oncologie",
}

DRUGNAME_TO_SERVICE = {
    "INSULIN": "endocrinologie",
    "METFORMIN": "endocrinologie",
    "AMOXICILLIN": "infectiologie",
    "CIPROFLOXACIN": "infectiologie",
    "CISPLATIN": "oncologie",
    "PACLITAXEL": "oncologie",
    "LEVETIRACETAM": "neurologie",
    "VALPROATE": "neurologie",
}


# ---------------------------------
# 3) Fonction d’inférence du service
# ---------------------------------

def infer_service(row: pd.Series) -> Optional[str]:
    main_reaction = str(row.get("main_reaction") or "").upper().strip()
    indication = str(row.get("drug_indication") or "").upper()
    drug_name = str(row.get("drug_name") or "").upper()

    # 1) Réaction principale EXACTE
    if main_reaction in REACTION_TO_SERVICE:
        return REACTION_TO_SERVICE[main_reaction]

    # 2) Réaction principale par MOTS-CLÉS, selon l'ordre de priorité
    for service in SERVICE_PRIORITY:
        keywords = REACTION_KEYWORDS_BY_SERVICE.get(service, [])
        for kw in keywords:
            if kw in main_reaction:
                return service

    # 3) Indication
    for key, service in INDICATION_TO_SERVICE.items():
        if key in indication:
            return service

    # 4) Nom du médicament
    for key, service in DRUGNAME_TO_SERVICE.items():
        if key in drug_name:
            return service

    return None


# ---------------------------------
# 4) Pipeline principal
# ---------------------------------

def main() -> None:
    if not os.path.exists(INPUT_CSV):
        log(f"❌ Fichier introuvable : {INPUT_CSV}")
        raise SystemExit(1)

    log("Chargement du dataset propre...")

    # ✅ Correction du DtypeWarning : on fixe les types des colonnes 0 et 20
    #    - report_id                → string (il y a des valeurs comme 6594115-X)
    #    - drug_authorizationnumb   → string (codes / vide / mixte)
    df = pd.read_csv(
        INPUT_CSV,
        low_memory=False,
        dtype={
            "report_id": "string",
            "drug_authorizationnumb": "string",
        },
    )

    log(f"Nombre de lignes initiales : {len(df)}")

    # Application de l’inférence de service
    log("Annotation des lignes avec un service...")
    df["service"] = df.apply(infer_service, axis=1)

    # Séparation labeled / unlabeled
    df_labeled = df[df["service"].notna()].copy()
    df_unlabeled = df[df["service"].isna()].copy()

    log(f"Lignes annotées (service non nul)   : {len(df_labeled)}")
    log(f"Lignes non annotées (service NaN)   : {len(df_unlabeled)}")

    # Stats par service pour debug / QA
    if not df_labeled.empty:
        log("Répartition par service :")
        counts = df_labeled["service"].value_counts().sort_index()
        for service, n in counts.items():
            log(f"  - {service:20s} : {n}")

    # Export
    os.makedirs(os.path.dirname(OUTPUT_LABELED), exist_ok=True)

    df_labeled.to_csv(OUTPUT_LABELED, index=False, encoding="utf-8")
    df_unlabeled.to_csv(OUTPUT_UNLABELED, index=False, encoding="utf-8")

    log(f" Export df_labeled   -> {OUTPUT_LABELED}")
    log(f" Export df_unlabeled -> {OUTPUT_UNLABELED}")
    log("=== FIN faers_add_service_labels ===")


if __name__ == "__main__":
    main()
