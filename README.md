# Application d'Analyse Intelligente des Incidents Réseau RAN & ENV

## 📋 Contexte du Projet

L'équipe Support Radio et Transmission FH gère quotidiennement un grand nombre d'incidents sur les réseaux RAN (Radio Access Network) et ENV (Environnement). Actuellement traités manuellement via des fichiers Excel/CSV, ce projet vise à développer une application web intelligente pour automatiser la lecture, l'analyse et le suivi des incidents.

## 🎯 Objectifs

- Automatiser l'import et l'analyse des fichiers Excel/CSV d'incidents
- Classifier intelligemment les incidents ENV et RAN par type d'alarme
- Détecter les causes racines et les sites sources des incidents
- Fournir un tableau de bord interactif pour les techniciens
- Générer des rapports et statistiques détaillés
- Assurer un suivi historique via base de données SQL

## 🤖 Types d'Incidents Analysés

### Incidents ENV (Environnement)

| Type d'Alarme        | Description                            | Impact                |
| -------------------- | -------------------------------------- | --------------------- |
| Coupure du courant   | Perte totale d'alimentation électrique | Critique - Arrêt site |
| Batterie faible      | Niveau de charge sous le seuil minimum | Élevé                 |
| Batterie défaillante | Batterie hors service                  | Critique              |
| Variation du courant | Fluctuations anormales                 | Moyen                 |

### Incidents RAN (Radio Access Network)

| Type d'Alarme  | Description                                                   |
| -------------- | ------------------------------------------------------------- |
| CLOCK          | Détection du site origine causant la perte de synchronisation |
| Transmission   | Classification FH (Fibre Hertzienne) ou Filaire               |
| Sites partagés | Identification des sites TT ou Ooredoo                        |
| VSWR           | Détection des anomalies d'antennes                            |

## 🏗 Architecture Technique

                ┌───────────────────┐
                │   FRONTEND        │
                │ HTML/CSS/Bootstrap│
                └────────┬──────────┘
                         │
                ┌────────▼────────┐
                │   BACKEND + IA  │
                │  Python/Flask   │
                └────────┬────────┘
                         │
                ┌────────▼────────┐
                │   BASE SQL      │
                │ MySQL/SQLite    │
                └─────────────────┘

### Technologies Utilisées

| Couche          | Technologie            | Rôle                             |
| --------------- | ---------------------- | -------------------------------- |
| Frontend        | HTML5/CSS3/Bootstrap 5 | Interface utilisateur responsive |
| Frontend        | JavaScript/Chart.js    | Graphiques interactifs           |
| Backend         | Python 3.x / Flask     | API REST et logique métier       |
| IA/Analyse      | Pandas, NumPy          | Traitement Excel/CSV             |
| IA/ML           | Scikit-learn           | Classification automatique       |
| Base de données | MySQL                  | Stockage incidents               |
| ORM             | SQLAlchemy             | Connexion Python-SQL             |
| Exports         | ReportLab/OpenPyXL     | Génération PDF/Excel             |

## 💻 Fonctionnalités Principales

- **Import de fichiers** : Upload Excel (.xlsx) et CSV
- **Classification IA** : Détection automatique des alarmes ENV/RAN
- **Analyse avancée** :
  - Détection du site origine pour les incidents CLOCK
  - Identification du type de transmission (FH/Filaire)
  - Signalement des sites partagés (TT/Ooredoo)
  - Analyse des alarmes VSWR
- **Tableau de bord** : Visualisation interactive des incidents
- **Filtrage** : Par type, date, site, opérateur, catégorie
- **Export** : Rapports PDF et Excel
- **Historique** : Base de données SQL complète

## 🗄 Modèle de Base de Données

| Table       | Description                               |
| ----------- | ----------------------------------------- |
| sites       | Informations des sites réseau             |
| incidents   | Incidents importés des fichiers           |
| alarmes_env | Alarmes environnementales                 |
| alarmes_ran | Alarmes radio (CLOCK, VSWR, transmission) |
| rapports    | Historique des rapports générés           |

## 📦 Installation

```bash
# Cloner le repository
git clone https://github.com/mohamedaliabdelli/projet_incidents.git

# Accéder au dossier
cd projet_incidents

# Créer un environnement virtuel
python -m venv venv

# Activer l'environnement
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt

# Configurer la base de données
python init_db.py

# Lancer l'application
python app.py

📁 Structure du Projet
projet_incidents/
│
├── .env
├── .gitignore
├── architecture.md
├── README.md
├── requirements.txt
├── add_comments.py
│
├── backend/
│   ├── __init__.py
│   ├── app.py
│   ├── config.py
│   ├── batch_import.py
│   ├── init_mongo.py
│   │
│   ├── config/
│   │   ├── config.yaml
│   │   └── db_config.yaml
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── dashboard.py
│   │   ├── stats.py
│   │   ├── classify_api.py
│   │   ├── vswr.py
│   │   ├── clock.py
│   │   ├── rtwp.py
│   │   ├── impact_service.py
│   │   └── env_alarms.py
│   │
│   └── ml/
│       ├── classifier.py
│       ├── predictor.py
│       ├── model_train.py
│       ├── prepare_training_data.py
│       ├── alarm_classifier.pkl
│       ├── tfidf_vectorizer.pkl
│       │
│       ├── train/
│       │   ├── VSWR.csv
│       │   ├── clock.csv
│       │   ├── RTWP (interférence).csv
│       │   ├── alarmes environnement.csv
│       │   ├── impact service.csv
│       │   └── training_data.csv
│       │
│       └── raw_exports/
│           ├── VSWR.csv
│           ├── clock.csv
│           ├── RTWP (interférence).csv
│           ├── alarmes environnement.csv
│           └── impact service.csv
│
├── frontend/
│   ├── pages/
│   │   ├── index.html
│   │   ├── dashboard.html
│   │   ├── vswr.html
│   │   ├── clock.html
│   │   ├── rtwp.html
│   │   ├── impact_service.html
│   │   ├── env_alarms.html
│   │   └── map.html
│   │
│   ├── js/
│   │   ├── config.js
│   │   ├── dashboard-logic.js
│   │   ├── domain-page.js
│   │   └── style.js
│   │
│   ├── css/
│   │   ├── style.css
│   │   └── style_claire.css
│   │
│   └── assets/
│       ├── Orange_small_logo.png
│       └── images/
│           └── (répertoire vide — prêt pour les médias)
│
├── data/
│   ├── data_preparation.py
│   │
│   ├── raw/
│   │   ├── CurrentAlarms20260224111834894_1.xlsx
│   │   ├── CurrentAlarms20260224111834894_2.xlsx
│   │   ├── CurrentAlarms20260316111757102_1.xlsx
│   │   ├── CurrentAlarms20260316111757102_2.xlsx
│   │   ├── VSWR.xlsx
│   │   ├── clock.xlsx
│   │   ├── RTWP (interférence).xlsx
│   │   ├── alarmes environnement.xlsx
│   │   └── impact service.xlsx
│   │
│   └── processed/
│       ├── vswr_clean.csv
│       ├── clock_clean.csv
│       ├── rtwp_clean.csv
│       ├── alarmes_environnement_clean.csv
│       └── impact_service_clean.csv
│
└── database/
    ├── README.md
    ├── schema.sql
    │
    ├── migrations/
    │   ├── 001_create_vswr.sql
    │   ├── 002_create_clock.sql
    │   ├── 003_create_rtwp.sql
    │   ├── 004_create_env_alarms.sql
    │   └── 005_create_impact_service.sql
    │
    ├── queries/
    │   ├── vswr_queries.sql
    │   ├── clock_queries.sql
    │   ├── rtwp_queries.sql
    │   ├── env_queries.sql
    │   └── impact_queries.sql
    │
    └── seeds/
        ├── seed_vswr.sql
        ├── seed_clock.sql
        ├── seed_rtwp.sql
        ├── seed_env_alarms.sql
        └── seed_impact_service.sql

    └── api_reference.md              # Documentation des routes API
```
