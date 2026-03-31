import re

file_path = r"c:\Users\dali\OneDrive\Desktop\PFE\projet_incidents\frontend\js\dashboard-logic.js"

with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

comments = {
    "initClock": "// Initialise et met à jour l'horloge en temps réel dans la barre de navigation.",
    "checkDbStatus": "// Vérifie l'état de la connexion au serveur MongoDB en appelant l'API.",
    "setFilter": "// Applique un filtre sur l'état des alarmes (Cleared, Uncleared, Tous) et recharge la page.",
    "setDomain": "// Met à jour le domaine filtré (VSWR, Clock, etc.) et déclenche un rechargement des données.",
    "loadAllData": "// Récupère l'ensemble des données statistiques et met à jour tous les graphiques de la page.",
    "updateKPIs": "// Rafraîchit les valeurs affichées sur les 4 compteurs principaux (Total, Cleared...).",
    "initChart": "// Initialise ou réinitialise un graphique Chart.js donné en appliquant le thème actuel.",
    "renderWeeklyChart": "// Génère le graphique à barres affichant l'évolution du volume d'alarme semaine par semaine.",
    "renderSeverityChart": "// Construit la ligne de tendance qui compare l'évolution des niveaux de criticité (Critical, Major...).",
    "renderDonutChart": "// Affiche la répartition proportionnelle globale des incidents sous forme de graphique circulaire.",
    "renderRateChart": "// Génère un diagramme montrant le taux de résolution d'alarme (Cleared/Uncleared) par section.",
    "renderStatusChart": "// Construit un graphique pour comparer les volumes d'alarmes actives vs clôturées.",
    "renderTop10": "// Actualise le tableau principal répertoriant les 10 alarmes les plus fréquentes.",
    "renderBagots": "// Peuple le tableau détaillant spécifiquement les alarmes bagotantes de votre parc.",
    "onFileSelect": "// Permet de personnaliser et d'actualiser le conteneur graphique après sélection d'un fichier.",
    "doClassify": "// Déclenche l'envoi de données et utilise votre modèle d'IA pour catégoriser automatiquement vos alarmes.",
    "doImport": "// Prépare le processus d'import manuel, formatte et pousse le fichier source vers la base de données.",
    "doTrain": "// Envoie un fichier annoté pour entrainer et améliorer la précision de classification de votre modèle de ML.",
    "renderHistory": "// Lit les entrées récentes et alimente le tableau listant les historiques de traitements de fichiers.",
    "deleteHistory": "// Supprime localement et sur le serveur une ligne spécifique depuis votre panneau d'historique.",
    "showToast": "// Fait apparaitre une petite notification flottante en bas de l'écran pour confirmer une action.",
    "createToastEl": "// Crée initialement l'élément HTML discret (toast) s'il n'avait pas encore été ajouté au Document.",
    "toggleZoom": "// Bascule le mode plein écran et grise l'arrière plan pour mieux inspecter un graphique particulier.",
    "createZoomBg": "// Fabrique et masque un overlay translucide permettant de fondre l'arrière plan derrière un graphe agrandi.",
    "escapeHtml": "// Sécurise une chaine de texte contre l'injection de code afin de prévenir toute faille XSS.",
    "getThemeColors": "// Inspecte les préférences actuelles et renvoie les variables de couleur exactes pour ChartJS.",
    "loadTheme": "// Lit la dernière préférence de style sauvegardée (theme jour/nuit) au lancement du Dashboard.",
    "showClearModal": "// Rend visible une boîte de dialogue pour alerter et demander permission avant d'effacer les données.",
    "closeClearModal": "// Ferme la modale de suppression en réinitilisant son état.",
    "confirmClear": "// Confirme l'alerte pour effacer la base puis dirige vers la modale sécurité/authentification administrateur.",
    "closeAuthModal": "// Dissimule la fenêtre mot-de-passe tout en détruisant les caractères tapés précédemment pour sécurité.",
    "confirmAuth": "// Vérifie le niveau admin, interroge l'API pour effectuer le TRUNCATE et rafraichit totalement les stats."
}

def replace_fn(match):
    spaces = match.group(1)
    func_decl = match.group(2)
    func_name = match.group(3)
    
    if func_name in comments:
        # Insert the comment with the same indentation, followed by the original function
        return f"{spaces}{comments[func_name]}\n{spaces}{func_decl}{func_name}("
    return match.group(0)

# The regex matches:
# 1. Any leading whitespace/newlines at start of line -> so we preserve indentation
# 2. 'async function ' or 'function '
# 3. function name
# 4. the literal '('
new_content = re.sub(r'(^|\n)([ \t]*(?:async\s+)?function\s+)([A-Za-z0-9_]+)\(', replace_fn, content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(new_content)
