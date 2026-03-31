"""
Interface entre Flask et le modèle entraîné.
Charge le modèle en cache, fournit une fonction de prédiction
(predict) et permet d’ajouter de nouveaux exemples d’entraînement
(training_data.csv) pour ré-entraînement ultérieur.
"""
import os
import numpy as np

ML_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(ML_DIR, 'alarm_classifier.pkl')

_pipeline = None   # cache en mémoire


def _load():
    global _pipeline
    if _pipeline is None:
        try:
            import joblib
            _pipeline = joblib.load(MODEL_PATH)
        except Exception:
            _pipeline = None
    return _pipeline


def model_available():
    return os.path.exists(MODEL_PATH)


def build_feature(name, alarm_type):
    n = str(name or '').lower().strip()
    t = str(alarm_type or '').lower().strip()
    return f"{n} {n} {t}"


def predict(name, alarm_type):
    """
    Retourne (domain, confidence) ou (None, 0.0) si modèle absent.
    confidence : float entre 0 et 1
    """
    pipe = _load()
    if pipe is None:
        return None, 0.0
    try:
        text = build_feature(name, alarm_type)
        proba = pipe.predict_proba([text])[0]
        idx = np.argmax(proba)
        return pipe.classes_[idx], float(proba[idx])
    except Exception:
        return None, 0.0


def add_training_example(name, alarm_type, domain):
    """
    Ajoute un exemple d'entraînement dans training_data.csv
    Appelé depuis le dashboard quand l'utilisateur corrige une classification
    """
    import csv
    csv_path = os.path.join(ML_DIR, 'training_data.csv')
    file_exists = os.path.exists(csv_path)
    with open(csv_path, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['name', 'alarm_type', 'domain'])
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {'name': name, 'alarm_type': alarm_type, 'domain': domain})


def reload_model():
    """Force le rechargement du modèle (après ré-entraînement)"""
    global _pipeline
    _pipeline = None
    return _load() is not None
