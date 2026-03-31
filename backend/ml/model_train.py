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
"""
Script d’entraînement du modèle de machine learning (Random Forest + TF‑IDF).
Utilise un jeu de données annoté (BASE_TRAINING) et les corrections
utilisateur (training_data.csv). Sauvegarde le modèle entraîné
dans alarm_classifier.pkl pour une prédiction par l’API.
"""
"""
ml/model_train.py
Entraînement du classificateur d'alarmes pour DRS 003 - Incident Management
Utilise TF-IDF + RandomForestClassifier
"""

import warnings
from sklearn.metrics import classification_report, accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from pathlib import Path
import pandas as pd
import joblib
warnings.filterwarnings('ignore')

# Chemins
TRAIN_FILE = Path(__file__).parent / "train" / "training_data.csv"
MODEL_PATH = Path(__file__).parent / "alarm_classifier.pkl"
VECTORIZER_PATH = Path(__file__).parent / "tfidf_vectorizer.pkl"


def train_classifier():
    print("🚀 Démarrage de l'entraînement du classificateur DRS 003...\n")

    # 1. Chargement des données
    if not TRAIN_FILE.exists():
        print(f"❌ Fichier non trouvé : {TRAIN_FILE}")
        print("   Exécutez d'abord : python -m ml.prepare_training_data")
        return False

    df = pd.read_csv(TRAIN_FILE, encoding='utf-8-sig')
    print(f"✅ Données chargées : {len(df)} alarmes")
    print(f"   Répartition des classes :\n{df['label'].value_counts()}\n")

    # 2. Séparation features / target
    X = df['description']
    y = df['label']

    # 3. Vectorisation TF-IDF
    vectorizer = TfidfVectorizer(
        max_features=5000,
        ngram_range=(1, 2),
        stop_words=None,          # On garde tout car termes techniques importants
        lowercase=True
    )

    X_tfidf = vectorizer.fit_transform(X)
    print(f"✅ Vectorisation TF-IDF terminée : {X_tfidf.shape[1]} features")

    # 4. Split train/test
    X_train, X_test, y_train, y_test = train_test_split(
        X_tfidf, y, test_size=0.2, random_state=42, stratify=y
    )

    # 5. Entraînement du modèle
    print("🔄 Entraînement du Random Forest...")
    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_split=2,
        random_state=42,
        n_jobs=-1
    )
    model.fit(X_train, y_train)

    # 6. Évaluation
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)

    print(
        f"\n✅ Entraînement terminé ! Accuracy sur test : {accuracy:.4f} ({accuracy*100:.2f}%)")
    print("\nRapport de classification détaillé :")
    print(classification_report(y_test, y_pred))

    # 7. Sauvegarde du modèle et du vectorizer
    joblib.dump(model, MODEL_PATH)
    joblib.dump(vectorizer, VECTORIZER_PATH)

    print(f"\n💾 Modèle sauvegardé → {MODEL_PATH}")
    print(f"💾 Vectorizer sauvegardé → {VECTORIZER_PATH}")
    print("\n🎯 Le classificateur est maintenant prêt à être utilisé dans classify_api.py")

    return True


if __name__ == "__main__":
    train_classifier()
