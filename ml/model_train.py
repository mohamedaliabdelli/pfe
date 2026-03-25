"""
DRS 003 — Modèle de classification des alarmes réseau
======================================================
Script d'entraînement : TF-IDF + Random Forest
À exécuter dans Anaconda :

    conda activate base
    pip install scikit-learn pandas joblib
    python ml/model_train.py

Le modèle entraîné est sauvegardé dans : ml/alarm_classifier.pkl
Il est ensuite utilisé automatiquement par Flask pour classifier
les alarmes lors de l'import.

Ajout de nouvelles données d'entraînement :
    - Via le dashboard : bouton "Corriger classification"
    - Via fichier CSV : modifier ml/training_data.csv
    - Puis relancer : python ml/model_train.py
"""

import os
import json
import pandas as pd
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import joblib
import warnings
warnings.filterwarnings('ignore')

# ── Chemins ──────────────────────────────────────────────────
ML_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(ML_DIR, 'alarm_classifier.pkl')
TRAIN_PATH = os.path.join(ML_DIR, 'training_data.csv')
LABELS_PATH = os.path.join(ML_DIR, 'label_names.json')

DOMAINS = ['VSWR', 'Clock', 'RTWP', 'ENV', 'Impact Service', 'Autres']

# ── Données d'entraînement de base ───────────────────────────
# Format : (name, alarm_type, domain)
BASE_TRAINING = [
    # ─── VSWR ───────────────────────────────────────────────
    ("RF Unit VSWR Alarm",                    "Equipment Alarm",     "VSWR"),
    ("RF Unit VSWR High",                     "Equipment Alarm",     "VSWR"),
    ("VSWR Threshold Exceeded",               "Performance Alarm",   "VSWR"),
    ("Antenna VSWR Out of Range",             "Equipment Alarm",     "VSWR"),
    ("TX VSWR Alarm",                         "Equipment Alarm",     "VSWR"),
    ("RRU VSWR Alarm",                        "Equipment Alarm",     "VSWR"),
    ("RF Cable VSWR Alarm",                   "Equipment Alarm",     "VSWR"),
    ("Antenna Port VSWR Alarm",               "Equipment Alarm",     "VSWR"),
    ("VSWR Module Alarm",                     "Equipment Alarm",     "VSWR"),
    ("VSWR Degraded",                         "Performance Alarm",   "VSWR"),
    ("Antenna Return Loss Alarm",             "Equipment Alarm",     "VSWR"),
    ("RF Feeder VSWR Warning",                "Equipment Alarm",     "VSWR"),
    ("VSWR Critical Threshold",               "Performance Alarm",   "VSWR"),
    ("Port VSWR Over Threshold",              "Equipment Alarm",     "VSWR"),
    ("Antenna VSWR Abnormal",                 "Equipment Alarm",     "VSWR"),

    # ─── Clock ──────────────────────────────────────────────
    ("External Clock Reference Lost",         "Communication Alarm", "Clock"),
    ("Clock Source Lost",                     "Equipment Alarm",     "Clock"),
    ("Synchronization Lost",                  "Equipment Alarm",     "Clock"),
    ("PTP Clock Out of Lock",                 "Equipment Alarm",     "Clock"),
    ("GPS Clock Failure",                     "Equipment Alarm",     "Clock"),
    ("NTP Synchronization Failed",            "Equipment Alarm",     "Clock"),
    ("Clock Holdover Mode",                   "Equipment Alarm",     "Clock"),
    ("Clock Quality Degraded",                "Performance Alarm",   "Clock"),
    ("Stratum Level Change",                  "Equipment Alarm",     "Clock"),
    ("PLL Out of Lock",                       "Equipment Alarm",     "Clock"),
    ("Clock Reference Alarm",                 "Equipment Alarm",     "Clock"),
    ("GNSS Clock Lost",                       "Equipment Alarm",     "Clock"),
    ("IP Clock Link Failure",                 "Communication Alarm", "Clock"),
    ("Frequency Synchronization Alarm",       "Equipment Alarm",     "Clock"),
    ("Time Synchronization Error",            "Equipment Alarm",     "Clock"),
    ("Clock Timing Source Failed",            "Equipment Alarm",     "Clock"),

    # ─── RTWP ───────────────────────────────────────────────
    ("Cell RTWP Excessive Interference",      "Performance Alarm",   "RTWP"),
    ("RTWP High Threshold Exceeded",          "Performance Alarm",   "RTWP"),
    ("Uplink Interference Detected",          "Performance Alarm",   "RTWP"),
    ("Wideband Power High",                   "Performance Alarm",   "RTWP"),
    ("Noise Floor High",                      "Performance Alarm",   "RTWP"),
    ("RTWP Threshold Exceeded",               "Performance Alarm",   "RTWP"),
    ("Uplink Quality Degraded",               "Performance Alarm",   "RTWP"),
    ("Cell RTWP Warning",                     "Performance Alarm",   "RTWP"),
    ("Received Total Wideband Power High",    "Performance Alarm",   "RTWP"),
    ("UL Interference Source Detected",       "Performance Alarm",   "RTWP"),
    ("RX Interference High",                  "Performance Alarm",   "RTWP"),
    ("RTWP Degraded Performance",             "Performance Alarm",   "RTWP"),
    ("Interference Level High",               "Performance Alarm",   "RTWP"),
    ("Cell Uplink Noise High",                "Performance Alarm",   "RTWP"),
    ("RTWP Above Critical Threshold",         "Performance Alarm",   "RTWP"),

    # ─── ENV ────────────────────────────────────────────────
    ("Mains Input Out Of Range",              "Equipment Alarm",     "ENV"),
    ("Battery Low Voltage",                   "Equipment Alarm",     "ENV"),
    ("High Temperature Alarm",                "Equipment Alarm",     "ENV"),
    ("Fan Unit Failure",                      "Equipment Alarm",     "ENV"),
    ("Flooding Alarm",                        "Equipment Alarm",     "ENV"),
    ("Smoke Detected",                        "Equipment Alarm",     "ENV"),
    ("High Humidity Alarm",                   "Equipment Alarm",     "ENV"),
    ("Door Open Alarm",                       "Equipment Alarm",     "ENV"),
    ("Unauthorized Access",                   "Equipment Alarm",     "ENV"),
    ("AC Power Failure",                      "Equipment Alarm",     "ENV"),
    ("Cooling System Failure",                "Equipment Alarm",     "ENV"),
    ("Generator Start",                       "Equipment Alarm",     "ENV"),
    ("UPS Battery Low",                       "Equipment Alarm",     "ENV"),
    ("Rectifier Failure",                     "Equipment Alarm",     "ENV"),
    ("DC Voltage Out of Range",               "Equipment Alarm",     "ENV"),
    ("Cabinet Temperature High",              "Equipment Alarm",     "ENV"),
    ("Power Supply Failure",                  "Equipment Alarm",     "ENV"),
    ("Electrical Supply Abnormal",            "Equipment Alarm",     "ENV"),
    ("Shelter Temperature High",              "Equipment Alarm",     "ENV"),
    ("Diesel Generator Alarm",                "Equipment Alarm",     "ENV"),
    ("AC Input Abnormal",                     "Equipment Alarm",     "ENV"),
    ("Fire Alarm",                            "Equipment Alarm",     "ENV"),
    ("Intrusion Detection",                   "Equipment Alarm",     "ENV"),
    ("Battery Discharge",                     "Equipment Alarm",     "ENV"),
    ("Thermal Protection Alarm",              "Equipment Alarm",     "ENV"),

    # ─── Impact Service ─────────────────────────────────────
    ("NE Is Disconnected from OSS",
     "Communication Alarm", "Impact Service"),
    ("Cell Out of Service",                   "Service Alarm",       "Impact Service"),
    ("Cell Traffic Unavailable",
     "Service Alarm",       "Impact Service"),
    ("Local Cell Unusable",                   "Service Alarm",       "Impact Service"),
    ("NE Unreachable",                        "Communication Alarm", "Impact Service"),
    ("SCTP Link Failure",                     "Communication Alarm", "Impact Service"),
    ("X2 Interface Failure",                  "Communication Alarm", "Impact Service"),
    ("Cell Call Drop High",                   "Performance Alarm",   "Impact Service"),
    ("Radio Link Failure",                    "Communication Alarm", "Impact Service"),
    ("Cell Blocked",                          "Service Alarm",       "Impact Service"),
    ("PCI Conflict",                          "Configuration Alarm", "Impact Service"),
    ("Traffic Impact Detected",
     "Performance Alarm",   "Impact Service"),
    ("Service Degraded",                      "Performance Alarm",   "Impact Service"),
    ("LTE Cell Unavailable",                  "Service Alarm",       "Impact Service"),
    ("NE Disconnected",                       "Communication Alarm", "Impact Service"),
    ("IP PM Link Failure",                    "Communication Alarm", "Impact Service"),
    ("Certificate Expiry",                    "Configuration Alarm", "Impact Service"),
    ("Cell Out of Coverage",                  "Service Alarm",       "Impact Service"),
    ("Handover Failure High",                 "Performance Alarm",   "Impact Service"),
    ("Throughput Degraded",                   "Performance Alarm",   "Impact Service"),
]


def build_feature(name, alarm_type):
    """Combine name + type en une chaîne de texte pour TF-IDF"""
    n = str(name or '').lower().strip()
    t = str(alarm_type or '').lower().strip()
    # Poids double sur le nom car plus discriminant
    return f"{n} {n} {t}"


def load_training_data():
    """Charge les données de base + données ajoutées par l'utilisateur"""
    rows = [{'text': build_feature(n, t), 'label': d}
            for n, t, d in BASE_TRAINING]

    # Charge les données supplémentaires ajoutées via le dashboard
    if os.path.exists(TRAIN_PATH):
        try:
            df = pd.read_csv(TRAIN_PATH, encoding='utf-8')
            for _, row in df.iterrows():
                name = str(row.get('name', '') or '')
                atype = str(row.get('alarm_type', '') or '')
                label = str(row.get('domain', '') or '').strip()
                if label in DOMAINS and name:
                    rows.append({'text': build_feature(
                        name, atype), 'label': label})
            print(
                f"  + {len(df)} exemples utilisateur chargés depuis training_data.csv")
        except Exception as e:
            print(f"  ! Erreur lecture training_data.csv : {e}")

    df = pd.DataFrame(rows)
    print(
        f"  Total : {len(df)} exemples · Domaines : {df['label'].value_counts().to_dict()}")
    return df


def train():
    print("\n" + "="*55)
    print("  DRS 003 — Entraînement du classificateur d'alarmes")
    print("="*55)

    df = load_training_data()

    X = df['text'].values
    y = df['label'].values

    # ── Pipeline : TF-IDF + Random Forest ────────────────────
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(
            ngram_range=(1, 3),    # unigrammes, bigrammes, trigrammes
            max_features=5000,
            min_df=1,
            sublinear_tf=True,
            analyzer='word',
            token_pattern=r'(?u)\b\w+\b',
        )),
        ('clf', RandomForestClassifier(
            n_estimators=200,
            max_depth=None,
            random_state=42,
            n_jobs=-1,
            class_weight='balanced',
        )),
    ])

    # ── Cross-validation ─────────────────────────────────────
    if len(df) >= 10:
        scores = cross_val_score(pipeline, X, y, cv=min(
            5, len(df)//5), scoring='accuracy')
        print(
            f"\n  Cross-validation accuracy : {scores.mean():.1%} ± {scores.std():.1%}")

    # ── Entraînement final sur toutes les données ─────────────
    pipeline.fit(X, y)

    # ── Rapport sur les données d'entraînement ───────────────
    y_pred = pipeline.predict(X)
    print("\n" + classification_report(y, y_pred, target_names=sorted(set(y))))

    # ── Sauvegarde ───────────────────────────────────────────
    joblib.dump(pipeline, MODEL_PATH)
    with open(LABELS_PATH, 'w') as f:
        json.dump(DOMAINS, f)

    print(f"\n  ✅ Modèle sauvegardé : {MODEL_PATH}")
    print(f"  ✅ Labels sauvegardés : {LABELS_PATH}")
    print("\n  Le modèle sera utilisé automatiquement par Flask.")
    print("="*55 + "\n")

    return pipeline


def predict_single(name, alarm_type, pipeline=None):
    """Prédit le domaine d'une alarme"""
    if pipeline is None:
        if not os.path.exists(MODEL_PATH):
            return None, 0.0
        pipeline = joblib.load(MODEL_PATH)

    text = build_feature(name, alarm_type)
    proba = pipeline.predict_proba([text])[0]
    classes = pipeline.classes_
    best_idx = np.argmax(proba)
    return classes[best_idx], float(proba[best_idx])


if __name__ == '__main__':
    pipeline = train()

    # Test rapide
    print("  Tests de prédiction :")
    tests = [
        ("RF Unit VSWR Alarm",          "Equipment Alarm"),
        ("External Clock Reference Lost", "Communication Alarm"),
        ("Cell RTWP Excessive",          "Performance Alarm"),
        ("Mains Input Out Of Range",     "Equipment Alarm"),
        ("NE Is Disconnected from OSS",  "Communication Alarm"),
        ("Unknown Alarm XYZ",            "Unknown Type"),
    ]
    for name, atype in tests:
        domain, confidence = predict_single(name, atype, pipeline)
        bar = '█' * int(confidence * 20)
        print(f"  [{bar:<20}] {confidence:.0%}  {domain:<20}  ← {name}")
