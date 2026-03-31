"""
Script d'import en masse de fichiers
Prépare les fichiers volumineux (découpage + échantillonnage) puis les envoie à l'API d'import du backend.
Utilisé pour l'intégration automatisée et les imports batch.
"""

import os
import sys
import requests
from pathlib import Path

# import local
from data_preparation import prepare_large_file

# config
BASE_URL = "http://127.0.0.1:5000/api"
RAW_DIR = r"c:\Users\dali\OneDrive\Desktop\PFE\projet_incidents\data\raw"

# endpoints API (à adapter selon vos blueprints)
IMPORT_ENDPOINT = f"{BASE_URL}/import"          # endpoint général d'import
IMPORT_VSWR = f"{BASE_URL}/vswr/import"
IMPORT_CLOCK = f"{BASE_URL}/clock/import"
IMPORT_RTWP = f"{BASE_URL}/rtwp/import"
IMPORT_IMPACT = f"{BASE_URL}/impact/import"
IMPORT_ENV = f"{BASE_URL}/env_alarms/import"

CHUNK_SIZE = 1024 * 1024  # 1 Mo par chunk pour l'upload


def import_file(filename: str, alarm_type: str = "general"):
    """
    Importe un fichier (petit ou volumineux) vers le backend.

    Args:
        filename (str): Nom du fichier dans le dossier RAW_DIR
        alarm_type (str): Type d'alarme pour router vers le bon endpoint 
                         ('vswr', 'clock', 'rtwp', 'impact', 'env', 'general')
    """
    file_path = Path(RAW_DIR) / filename

    if not file_path.exists():
        print(f"Erreur : Fichier non trouvé → {file_path}")
        return False

    # preparation des fichiers
    if filename.lower().endswith(('.xlsx', '.csv')):
        print(f"Préparation du fichier volumineux : {filename}...")

        prepared_path = prepare_large_file(
            str(file_path),
            max_lines=100_001,      # Limite raisonnable pour MongoDB + performance
            sample_size=25_000      # Échantillon pour tests/aperçu
        )

        if prepared_path is None:
            print("Échec de la préparation du fichier.")
            return False

        # On utilise le fichier préparé (découpé ou nettoyé)
        filename_to_import = os.path.basename(prepared_path)
        import_path = Path(prepared_path)

        print(f"Fichier préparé → {filename_to_import}")
    else:
        filename_to_import = filename
        import_path = file_path

    # selection de l'endpoint
    endpoint_map = {
        "vswr": IMPORT_VSWR,
        "clock": IMPORT_CLOCK,
        "rtwp": IMPORT_RTWP,
        "impact": IMPORT_IMPACT,
        "env": IMPORT_ENV,
    }

    endpoint = endpoint_map.get(alarm_type.lower(), IMPORT_ENDPOINT)

    # envoi vers l'api
    print(f"Import en cours : {filename_to_import} → {alarm_type.upper()}")

    try:
        with open(import_path, 'rb') as f:
            files = {'file': (filename_to_import, f,
                              'application/octet-stream')}
            data = {'alarm_type': alarm_type}

            response = requests.post(
                endpoint,
                files=files,
                data=data,
                timeout=300  # 5 minutes max
            )

        if response.status_code in (200, 201):
            print(f"Import réussi : {filename_to_import}")
            print(f"Réponse : {response.json().get('message', 'OK')}")
            return True
        else:
            print(f"Échec de l'import (HTTP {response.status_code})")
            print(f"Détail : {response.text[:500]}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"Erreur de connexion à l'API : {e}")
        return False
    except Exception as e:
        print(f"Erreur inattendue : {e}")
        return False


# mode batch / cli
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python batch_import.py <nom_du_fichier> [type_alarme]")
        print("  Exemples :")
        print("    python batch_import.py alarms_vswr.xlsx vswr")
        print("    python batch_import.py incidents.csv")
        sys.exit(1)

    filename = sys.argv[1]
    alarm_type = sys.argv[2] if len(sys.argv) > 2 else "general"

    success = import_file(filename, alarm_type)
    sys.exit(0 if success else 1)
