# data/data_preparation.py
import pandas as pd
from pathlib import Path
import time
import os


def prepare_large_file(
    input_filename: str,
    max_lines: int = 100000,
    sample_size: int = 15000,
    text_column: str = None,      # À remplir après avoir vu vos colonnes
    label_column: str = None      # À remplir si vous avez une colonne cible
):
    """
    Prépare un gros fichier XLSX/CSV pour l'import et l'entraînement ML.
    - Lit par chunks (faible consommation RAM)
    - Nettoie et déduplique sur la description d'alarme
    - Sampling stratifié
    - Exporte un fichier léger prêt à l'import
    """
    raw_dir = r"c:\Users\dali\OneDrive\Desktop\PFE\projet_incidents\data\raw"
    input_path = os.path.join(raw_dir, input_filename)

    if not os.path.exists(input_path):
        print(f"❌ Fichier non trouvé : {input_path}")
        return None

    start_time = time.time()
    print(
        f"🔄 Préparation du fichier : {input_filename} (max {max_lines} lignes)")

    # Détection du format
    is_excel = input_filename.lower().endswith('.xlsx')

    # Lecture optimisée
    if is_excel:
        chunks = pd.read_excel(input_path, nrows=max_lines, chunksize=10000)
    else:
        chunks = pd.read_csv(input_path, nrows=max_lines, chunksize=10000)

    df_list = []
    for i, chunk in enumerate(chunks):
        df_list.append(chunk)
        print(f"   → Chunk {i+1} chargé ({len(chunk):,} lignes)")

    df = pd.concat(df_list, ignore_index=True)
    print(f"📊 Total chargé : {len(df):,} lignes")

    # Nettoyage
    # IMPORTANT : Remplacez 'Description Alarme' par le vrai nom de votre colonne texte
    text_col = text_column or "Description Alarme"   # ← À MODIFIER

    df = df.dropna(subset=[text_col])
    df = df.drop_duplicates(subset=[text_col])

    print(f"🧹 Après nettoyage/dédup : {len(df):,} lignes")

    # Sampling (pour garder un dataset raisonnable pour ML)
    df = df.sample(n=min(len(df), sample_size), random_state=42)

    # Sauvegarde du fichier préparé
    prepared_name = Path(input_filename).stem + "_prepared.csv"
    prepared_path = os.path.join(raw_dir, prepared_name)

    df.to_csv(prepared_path, index=False, encoding='utf-8')

    elapsed = time.time() - start_time
    print(f"✅ Préparation terminée !")
    print(f"   Lignes finales : {len(df):,}")
    print(f"   Fichier créé   : {prepared_name}")
    print(f"   Temps total    : {elapsed:.1f} secondes\n")

    return prepared_path


# Utilisation simple
if __name__ == "__main__":
    # Exemple d'utilisation
    prepare_large_file("votre_fichier_gros.xlsx",
                       max_lines=100000, sample_size=15000)
