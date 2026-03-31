"""
ml/classifier.py
Classificateur d'alarmes pour DRS 003 - Incident Management
Version finale stable
"""

import sys
import os
import joblib
import pandas as pd
from pathlib import Path

# Chemins des fichiers du modèle
MODEL_PATH = Path(__file__).parent / "alarm_classifier.pkl"
VECTORIZER_PATH = Path(__file__).parent / "tfidf_vectorizer.pkl"

# Variables globales
model = None
vectorizer = None
DOMAIN_KNOWLEDGE = {
    "vswr": ["vswr", "reflected", "standing wave"],
    "clock": ["clock", "sync", "synchronisation"],
    "rtwp": ["rtwp", "interference", "rssi"],
    "impact_service": ["disconnected", "oml", "ne is disconnected"],
    "alarmes_environnement": ["power", "battery", "surge", "temperature"]
}

# Chargement du modèle au démarrage
try:
    if MODEL_PATH.exists() and VECTORIZER_PATH.exists():
        model = joblib.load(MODEL_PATH)
        vectorizer = joblib.load(VECTORIZER_PATH)
        print(f"✅ Modèle ML chargé - {len(DOMAIN_KNOWLEDGE)} domaines connus")
    else:
        print("⚠️ Fichiers du modèle non trouvés. Exécutez : python -m ml.model_train")
except Exception as e:
    print(f"❌ Erreur chargement modèle : {e}")
    model = None
    vectorizer = None


def get_classifier():
    return model


def predict_alarm(description: str):
    if model is None or vectorizer is None:
        return {"error": "Modèle non chargé"}
    try:
        X = vectorizer.transform([description])
        pred = model.predict(X)[0]
        proba = model.predict_proba(X)[0]
        confidence = float(max(proba)) * 100
        return {
            "predicted_label": pred,
            "confidence": round(confidence, 2),
            "description": description[:150]
        }
    except Exception as e:
        return {"error": str(e)}


def enrich_from_file(file_path):
    try:
        df = pd.read_csv(file_path, encoding='utf-8-sig', low_memory=False)
        print(f"✅ Fichier chargé : {len(df)} lignes")
        return df
    except Exception as e:
        print(f"❌ Erreur lecture {file_path} : {e}")
        return pd.DataFrame()


def reset_classifier():
    global model, vectorizer
    model = None
    vectorizer = None
    print("🔄 Classificateur réinitialisé")
    return True


print("✅ ml.classifier chargé avec succès")
