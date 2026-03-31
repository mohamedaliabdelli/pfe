"""backend/api/env_alarms.py"""
from flask import Blueprint, jsonify, request, current_app
from api.stats import get_status_query

env_alarms_bp = Blueprint('env_alarms', __name__)

def get_db():
    return current_app.config['DB']

@env_alarms_bp.route('/data')
def env_alarms_data():
    status = request.args.get('status', 'all')
    limit = int(request.args.get('limit', 500))
    query = get_status_query(status)
    try:
        db = get_db()
        rows = list(db.alarmes_environnement.find(query).sort("first_occurred", -1).limit(limit))
        for r in rows:
            r['_id'] = str(r['_id'])
        return jsonify({'data': rows, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
