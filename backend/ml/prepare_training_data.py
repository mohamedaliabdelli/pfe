"""
ml/prepare_training_data.py
Préparation des données d'entraînement pour DRS 003
Transforme les exports bruts Huawei (séparateur ;) en training_data.csv propre
"""

import pandas as pd
from pathlib import Path

# Chemins
RAW_DIR = Path(__file__).parent / "raw_exports"
TRAIN_DIR = Path(__file__).parent / "train"
TRAIN_DIR.mkdir(exist_ok=True)

# Mapping nom de fichier → label (doit correspondre à vos blueprints)
LABEL_MAP = {
    "VSWR.csv": "vswr",
    "clock.csv": "clock",
    "impact service.csv": "impact_service",
    "RTWP (interférence).csv": "rtwp",
    "alarmes environnement.csv": "alarmes_environnement"
}


def clean_huawei_alarm_file(file_path: Path) -> pd.DataFrame:
    """Nettoie un export Huawei avec parsing robuste"""
    print(f"📄 Traitement : {file_path.name}")

    try:
        # Lecture avec beaucoup de flexibilité (skip les premières lignes variables)
        df = pd.read_csv(
            file_path,
            sep=';',
            # On saute jusqu'à 15 lignes pour couvrir les en-têtes
            skiprows=range(0, 15),
            on_bad_lines='skip',
            low_memory=False,
            encoding='utf-8-sig'
        )

        # Nettoyage des noms de colonnes (supprime espaces et caractères invisibles)
        df.columns = [str(col).strip() for col in df.columns]

        # Détection de la colonne texte (priorité : Name > Alarm name > Comment > Additional Information)
        text_col = None
        for candidate in ['Name', 'Alarm name', 'Comment', 'Additional Information', 'name', 'alarm name']:
            for col in df.columns:
                if candidate.lower() in col.lower():
                    text_col = col
                    break
            if text_col:
                break

        if text_col is None:
            print(
                f"⚠️ Aucune colonne texte trouvée. Colonnes disponibles : {df.columns.tolist()[:15]}")
            print("   Essayez d'ouvrir le fichier dans Excel et notez le nom exact de la colonne qui contient le libellé de l'alarme.")
            return pd.DataFrame()

        # Extraction et nettoyage
        df_clean = df[[text_col]].copy()
        df_clean = df_clean.dropna(subset=[text_col])
        df_clean[text_col] = df_clean[text_col].astype(str).str.strip()
        df_clean = df_clean[df_clean[text_col] != '']

        df_clean = df_clean.rename(columns={text_col: 'description'})

        # Ajout du label
        label = LABEL_MAP.get(file_path.name, "unknown")
        df_clean['label'] = label

        print(
            f"   ✅ {len(df_clean)} alarmes extraites | Label : {label} | Colonne utilisée : '{text_col}'")
        return df_clean

    except Exception as e:
        print(f"❌ Erreur lors du traitement de {file_path.name} : {e}")
        return pd.DataFrame()


# ====================== Exécution principale ======================
all_data = []

for filename in LABEL_MAP.keys():
    file_path = RAW_DIR / filename
    if file_path.exists():
        df_part = clean_huawei_alarm_file(file_path)
        if not df_part.empty:
            all_data.append(df_part)
    else:
        print(f"❌ Fichier introuvable : {filename}")

if all_data:
    training_df = pd.concat(all_data, ignore_index=True)

    # Suppression des doublons éventuels
    training_df = training_df.drop_duplicates(subset=['description'])

    output_path = TRAIN_DIR / "training_data.csv"
    training_df.to_csv(output_path, index=False, encoding='utf-8-sig')

    print("\n" + "="*70)
    print("✅ DATASET D'ENTRAÎNEMENT GÉNÉRÉ AVEC SUCCÈS")
    print(f"   Fichier créé → {output_path}")
    print(f"   Total alarmes uniques : {len(training_df)}")
    print("\nRépartition par label :")
    print(training_df['label'].value_counts())
    print("="*70)

else:
    print("❌ Aucun fichier valide traité. Vérifiez le dossier raw_exports/")
