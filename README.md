# 🚀 Application d'Analyse Intelligente des Incidents Réseau

## 📋 Contexte du Projet

L'équipe Support Radio et Transmission FH gère quotidiennement un flux massif d'incidents sur les réseaux **RAN** (Radio Access Network) et **ENV** (Environnement). Ce projet industrialise le traitement de ces incidents (auparavant manuel via Excel) grâce à une application web intelligente capable d'automatiser l'import, la classification et la visualisation des données en temps réel.

---

## 🎯 Objectifs

- **Automatisation** : Importation en masse et nettoyage des fichiers XLSX/CSV provenant d'Ericsson OSS/ENM.
- **Classification IA** : Utilisation du Machine Learning (Random Forest) pour catégoriser automatiquement les alarmes.
- **Analyse Métier** :
  - Détection des causes racines pour les incidents **CLOCK**.
  - Analyse des interférences **RTWP**.
  - Suivi des anomalies d'antennes **VSWR**.
  - Monitoring des alarmes critiques de service (**Impact Service**).
  - Gestion des alarmes environnementales (Energie, Température).
- **Dashboarding** : Visualisation interactive via **Chart.js**.

---

## 🏗️ Architecture Technique

```mermaid
graph TD
    A[Fichiers Bruts .xlsx] -->|Pipeline Python| B(Nettoyage & Normalisation)
    B --> C{Base de Données}
    C -->|NoSQL| D[MongoDB - projet_incidents]
    D --> E[Backend Flask API]
    E -->|Machine Learning| F[Classifier Scikit-Learn]
    E --> G[Frontend JavaScript]
    G --> H[Dashboard Interactif]
```

### Stack Technologique

| Couche               | Technologie               | Rôle                                            |
| :------------------- | :------------------------ | :---------------------------------------------- |
| **Frontend**         | HTML5 / CSS3 / Vanilla JS | Interface utilisateur moderne et responsive.    |
| **Visualisation**    | Chart.js                  | Graphiques dynamiques et KPIs.                  |
| **Backend**          | Python 3.10+ / Flask      | Serveur API REST et orchestrateur de données.   |
| **Machine Learning** | Scikit-Learn / Pandas     | Entraînement et prédiction (Random Forest).     |
| **Base de Données**  | **MongoDB**               | Stockage flexible orienté documents.            |
| **Traitement**       | OpenPyXL / NumPy          | Lecture et traitement massif de fichiers Excel. |

---

## 🗄️ Structure de la Base de Données (MongoDB)

La base de données nommée `projet_incidents` est structurée en 5 domaines métiers principaux :

1.  **`vswr`** : Alarmes sur le matériel radio.
2.  **`clock`** : Problèmes de synchronisation.
3.  **`rtwp`** : Interférences radioélectriques.
4.  **`impact_service`** : Alarmes affectant les clients finaux.
5.  **`alarmes_environnement`** : Energie, climatisation, sécurité.
6.  **`import_history`** : Suivi technique des chargements de données.

---

## 📁 Structure du Projet

```text
projet_incidents/
├── backend/                  # Serveur API Flask
│   ├── api/                  # Blueprints par domaine (vswr, clock, stats...)
│   ├── ml/                   # Modèles d'IA et scripts d'entraînement
│   ├── config/               # Configuration YAML (App & DB)
│   └── app.py                # Point d'entrée principal
├── frontend/                 # Interface Client
│   ├── pages/                # Vues HTML (Dashboard, Map, etc.)
│   ├── js/                   # Logique client et appels API
│   └── css/                  # Design et styles
├── data/                     # Pipeline de données
│   ├── raw/                  # Fichiers XLSX bruts (OSS)
│   └── processed/            # Fichiers CSV nettoyés
├── database/                 # Référence historique (SQL) et migrations
├── architecture.md           # Documentation détaillée de la structure
└── db_detaile.md             # Statistiques et détails de la base MongoDB
```

---

## 🚀 Installation et Démarrage

### 1. Pré-requis

- Python 3.10 ou supérieur.
- MongoDB installé et en cours d'exécution (`net start MongoDB`).

### 2. Installation

```bash
# Cloner le repository
git clone https://github.com/mohamedaliabdelli/projet_incidents.git
cd projet_incidents

# Créer l'environnement virtuel
python -m venv venv
source venv/Scripts/activate # Windows

# Installer les dépendances
pip install -r requirements.txt
```

### 3. Initialisation de la Base

```bash
# Créer les collections et les index dans MongoDB
python backend/batch_import.py
```

### 4. Lancement

```bash
# Démarrer le serveur
python backend/app.py
```

L'application est alors accessible sur : **`http://localhost:5000`**

---

## 🤖 Intelligence Artificielle

Le modèle intégré est basé sur un algorithme **Random Forest** entraîné sur l'historique des alarmes qualifiées.

- **Entraînement** : `python backend/ml/model_train.py`
- **Utilisation** : L'API `/api/classify` permet de prédire le domaine d'une alarme en temps réel à partir de son nom et de son type.

---

## 📝 Auteur

**Mohamed Ali Abdelli**  
_Projet de Fin d'Études (PFE) - Incident Management System_
