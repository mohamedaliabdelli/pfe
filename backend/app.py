"""
Lancer : python backend/app.py
"""

from api.vswr import vswr_bp
from api.clock import clock_bp
from api.rtwp import rtwp_bp
from api.env_alarms import env_alarms_bp
from api.impact_service import impact_service_bp
from api.stats import stats_bp, get_db
from api.classify_api import classify_bp
import os
import sys
import yaml
import pymysql
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from api.dashboard import dashboard_bp

# ── Chemins ────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
ML_DIR = os.path.join(ROOT_DIR, 'ml')

# Ajouter backend/ et ml/ au path
sys.path.insert(0, BASE_DIR)
sys.path.insert(0, ML_DIR)

# ── Imports blueprints ─────────────────────────────────────────

# ── Chargement config ──────────────────────────────────────────


def load_config():
    cfg = {}
    cfg_path = os.path.join(BASE_DIR, 'config', 'config.yaml')
    db_path = os.path.join(BASE_DIR, 'config', 'db_config.yaml')
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding='utf-8') as f:
            cfg = yaml.safe_load(f) or {}
    if os.path.exists(db_path):
        with open(db_path, encoding='utf-8') as f:
            db = yaml.safe_load(f) or {}
            cfg['database'] = db.get('database', {})
    return cfg


CONFIG = load_config()
DB = CONFIG.get('database', {})

os.environ['DB_HOST'] = str(DB.get('host',     'localhost'))
os.environ['DB_PORT'] = str(DB.get('port',     3306))
os.environ['DB_USER'] = str(DB.get('user',     'root'))
os.environ['DB_PASSWORD'] = str(DB.get('password', ''))
os.environ['DB_NAME'] = str(DB.get('name',     'incidents_reseau'))

# ── Creation Flask ─────────────────────────────────────────────
app = Flask(__name__, static_folder=os.path.join(ROOT_DIR, 'frontend'))
CORS(app)

app.config['DB'] = {
    'host':     os.environ['DB_HOST'],
    'port':     int(os.environ['DB_PORT']),
    'user':     os.environ['DB_USER'],
    'password': os.environ['DB_PASSWORD'],
    'database': os.environ['DB_NAME'],
}

# ── Blueprints ─────────────────────────────────────────────────
app.register_blueprint(stats_bp,          url_prefix='/api')
app.register_blueprint(vswr_bp,           url_prefix='/api/vswr')
app.register_blueprint(clock_bp,          url_prefix='/api/clock')
app.register_blueprint(rtwp_bp,           url_prefix='/api/rtwp')
app.register_blueprint(env_alarms_bp,     url_prefix='/api/env')
app.register_blueprint(impact_service_bp, url_prefix='/api/impact')
app.register_blueprint(dashboard_bp)
app.register_blueprint(classify_bp)

# ── Routes frontend ────────────────────────────────────────────


@app.route('/')
def root():
    return send_from_directory(os.path.join(ROOT_DIR, 'frontend', 'pages'), 'index.html')


@app.route('/pages/<path:filename>')
def pages(filename):
    return send_from_directory(os.path.join(ROOT_DIR, 'frontend', 'pages'), filename)


@app.route('/css/<path:filename>')
def css(filename):
    return send_from_directory(os.path.join(ROOT_DIR, 'frontend', 'css'), filename)


@app.route('/js/<path:filename>')
def js(filename):
    return send_from_directory(os.path.join(ROOT_DIR, 'frontend', 'js'), filename)


@app.route('/assets/<path:filename>')
def assets(filename):
    return send_from_directory(os.path.join(ROOT_DIR, 'frontend', 'assets'), filename)

# ── /api/status ────────────────────────────────────────────────


@app.route('/api/status')
def api_status():
    print(">>> GET /api/status")
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT 1")
        db.close()
        res = {
            'status':   'ok',
            'database': os.environ['DB_NAME'],
            'host':     os.environ['DB_HOST'],
        }
        print("<<< 200 OK", res)
        return jsonify(res)
    except Exception as e:
        print("<<< 500 ERROR", str(e))
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ── /api/config ────────────────────────────────────────────────


# ── Lancement ──────────────────────────────────────────────────
if __name__ == '__main__':
    app_cfg = CONFIG.get('app', {})
    print("=" * 55)
    print("  DRS 003 — Backend Flask")
    print("  DB  : {}:{}/{}".format(
        os.environ['DB_HOST'], os.environ['DB_PORT'], os.environ['DB_NAME']))
    print("  URL : http://localhost:{}".format(app_cfg.get('port', 5000)))
    print("=" * 55)
    app.run(
        host=app_cfg.get('host',  '0.0.0.0'),
        port=app_cfg.get('port',  5000),
        debug=app_cfg.get('debug', True)
    )
