# backend/app.py
from flask import Flask, render_template
from config import load_config  # si vous avez une fonction de config
# Importez vos blueprints
from api.dashboard import dashboard_bp
from api.stats import stats_bp
from api.vswr import vswr_bp
from api.clock import clock_bp
from api.rtwp import rtwp_bp
from api.impact_service import impact_bp
from api.env_alarms import env_alarms_bp
from api.classify_api import classify_bp

# ===================== CONFIGURATION FLASK =====================
app = Flask(__name__,
            # ← Tous les assets (js, css, assets)
            static_folder='../frontend',
            template_folder='../frontend/pages')   # ← Tous les fichiers HTML

app.config.from_pyfile('../config/config.yaml', silent=True)

# ===================== ENREGISTREMENT DES BLUEPRINTS =====================
app.register_blueprint(dashboard_bp, url_prefix='/api')
app.register_blueprint(stats_bp, url_prefix='/api')
app.register_blueprint(vswr_bp, url_prefix='/api')
app.register_blueprint(clock_bp, url_prefix='/api')
app.register_blueprint(rtwp_bp, url_prefix='/api')
app.register_blueprint(impact_bp, url_prefix='/api')
app.register_blueprint(env_alarms_bp, url_prefix='/api')
app.register_blueprint(classify_bp, url_prefix='/api')

# ===================== ROUTES PRINCIPALES =====================


@app.route('/')
@app.route('/dashboard')
def dashboard():
    """Page principale du Dashboard DRS"""
    return render_template('dashboard.html')


@app.route('/vswr')
def vswr_page():
    return render_template('vswr.html')


@app.route('/clock')
def clock_page():
    return render_template('clock.html')

# Ajoutez les autres pages selon vos besoins (rtwp, impact, env...)


if __name__ == '__main__':
    config = load_config()  # ou votre méthode de chargement
    app.run(host='0.0.0.0',
            port=config.get('port', 5000),
            debug=config.get('debug', True))
