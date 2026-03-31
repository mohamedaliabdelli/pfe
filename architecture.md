# Architecture du Projet : DRS 003 — Incident Management

Voici l'architecture complète de votre projet **DRS 003 — Incident Management**, avec le détail des dossiers et des fichiers, ainsi que leur utilité respective.

### 📁 Racine du Projet
*   **`app.py`** (dans `backend/`) : Point d'entrée principal du backend Flask. Il configure l'application, initialise la connexion à la base de données et enregistre toutes les routes (blueprints).
*   **`init_mongo.py`** : Script d'initialisation de la base de données MongoDB. Il crée les collections nécessaires (`vswr`, `clock`, etc.) et configure les index pour optimiser les recherches.
*   **`batch_import.py`** : Script utilitaire permettant d'importer en masse des fichiers de données Excel/CSV vers la base de données via l'API, sans passer par l'interface web.
*   **`requirements.txt`** : Liste de toutes les bibliothèques Python nécessaires pour faire tourner le projet (Flask, PyMongo, Pandas, Scikit-learn, etc.).
*   **`.env`** : Fichier (généralement caché) contenant les variables d'environnement locales (clés secrètes, configuration spécifique).
*   **`.gitignore`** : Définit quels fichiers ou dossiers (comme `.env`, ou les environnements virtuels) ne doivent pas être synchronisés sur Git.

---

### 📁 `backend/` — Serveur et API
Ce dossier contient toute la logique côté serveur de l'application.

*   **`config/`** : Dossier de configuration.
    *   **`db_config.yaml`** : Configuration de la connexion MongoDB (URI, nom de la base de données).
    *   **`config.yaml`** : Paramètres globaux de l'application Flask (port, mode debug, etc.).
*   **`api/`** : Sous-dossier contenant les "Blueprints" Flask (les différentes routes de l'API).
    *   **`stats.py`** : Endpoints fournissant les statistiques globales et des fonctions utilitaires partagées.
    *   **`dashboard.py`** : Gère l'affichage du tableau de bord global, les statistiques consolidées et le suivi de l'historique d'importation.
    *   **`classify_api.py`** : Interface API permettant d'utiliser le modèle de Machine Learning pour classer automatiquement les nouvelles alarmes.
    *   **`vswr.py`** : Gère spécifiquement la réception et la consultation des alarmes liées aux problèmes matériels de type VSWR.
    *   **`clock.py`** : Gère les alarmes liées à la synchronisation et à l'horloge réseau.
    *   **`rtwp.py`** : Gère les alarmes liées aux interférences radio (RTWP).
    *   **`impact_service.py`** : Gère les alarmes critiques impactant directement le service client.
    *   **`env_alarms.py`** : Gère les alarmes liées à l'environnement des sites (énergie, température, sécurité).

---

### 📁 `ml/` — Intelligence Artificielle (Machine Learning)
Ce dossier gère la classification automatique des alarmes incidentes.

*   **`classifier.py`** : Contient la logique de classification basée sur des mots-clés, des correspondances (matching) et la similarité textuelle (TF-IDF).
*   **`model_train.py`** : Script utilisé pour entraîner le modèle d’intelligence artificielle principal (Random Forest) en utilisant des données textuelles extraites des alarmes.
*   **`alarm_classifier.pkl`** : C'est le fichier du modèle IA une fois entraîné (sérialisé). Le backend le charge directement pour faire des prédictions.
*   **`training_data.csv`** : Fichier contenant les données (historique qualifié) fournies au script d'entraînement pour apprendre à l'IA comment catégoriser les alarmes.

---

### 📁 `frontend/` — Interface Utilisateur (Web)
Contient tout ce qui est affiché dans le navigateur de l'utilisateur.

*   **`pages/`** : Contient les fichiers HTML (ex: `index.html` pour le Dashboard, et les pages dédiées par domaine comme la page VSWR).
*   **`js/`** : Les scripts JavaScript côté client. Ils se chargent d'appeler le backend (API Flask), de récupérer les données (JSON) et de rendre les graphiques ou mettre à jour les tableaux dynamiquement.
*   **`css/`** : Les feuilles de style utilisées pour le design de l'application (peut inclure des frameworks comme Bootstrap ou Tailwind, ainsi que des styles personnalisés).
*   **`assets/`** : Les images, icônes, polices et autres médias visuels utilisés par le frontend.

---

### 📁 `data/` — Données Sources
*   **`raw/`** : Dossier utilisé pour stocker temporairement ou de façon permanente les fichiers de données bruts (fichiers `.xlsx` ou `.csv` extraits de vos systèmes de supervision réseau) avant qu'ils ne soient importés dans l'application.

---

### 📁 `database/` — Historique et Schémas
*   **`schema.sql`** : Fichier contenant la structure originelle de la base de données relationnelle MySQL (tables, colonnes). Il sert maintenant de référence depuis que le projet a été migré vers la base de données orientée documents (MongoDB).
