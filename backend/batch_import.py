"""
Script d'initialisation de la base MongoDB pour DRS 003
Crée uniquement les 5 collections correspondant aux domaines métier :
- vswr, clock, rtwp, alarmes_environnement, impact_service
Ajoute les index nécessaires pour optimiser les performances.
"""

from pymongo import MongoClient, ASCENDING, DESCENDING


def setup_database():
    # Connexion au serveur MongoDB local
    client = MongoClient('mongodb://localhost:27017/')
    db = client['incidents_reseau']

    # Liste des collections STRICTEMENT limitées aux 5 domaines
    collections_a_creer = [
        'vswr',
        'clock',
        'rtwp',
        'alarmes_environnement',
        'impact_service',
        'import_history'          # Historique d'import conservé
    ]

    print("=== Configuration de la base MongoDB - DRS 003 ===")
    print(f"Base de données : {db.name}")
    print("Mode : 5 domaines uniquement (aucune collection 'autres_alarmes')")

    for nom_col in collections_a_creer:
        if nom_col not in db.list_collection_names():
            db.create_collection(nom_col)
            print(f"Collection '{nom_col}' créée.")
        else:
            print(f"La collection '{nom_col}' existe déjà.")

        # Création des index pour les collections de données (sauf import_history)
        if nom_col != 'import_history':
            print(f"   Création des index pour '{nom_col}'...")
            db[nom_col].create_index([("first_occurred", DESCENDING)])
            db[nom_col].create_index([("clearance_status", ASCENDING)])
            db[nom_col].create_index([("severity", ASCENDING)])
            db[nom_col].create_index([("alarm_id", ASCENDING)])
            db[nom_col].create_index([("rf_site_name", ASCENDING)])
            db[nom_col].create_index([("bbu_name", ASCENDING)])

    # Index spécifiques pour l'historique d'import
    print("   Configuration de l'historique d'import...")
    db.import_history.create_index([("imported_at", DESCENDING)])
    db.import_history.create_index([("status", ASCENDING)])

    print("\nToutes les collections et index sont prêts !")
    print("→ Le système utilise maintenant exclusivement les 5 domaines métier.")


if __name__ == "__main__":
    setup_database()
