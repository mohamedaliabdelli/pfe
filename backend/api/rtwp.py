"""backend/api/rtwp.py"""
from flask import Blueprint, jsonify, request, current_app
from api.stats import get_status_query

rtwp_bp = Blueprint('rtwp', __name__)

def get_db():
    return current_app.config['DB']

@rtwp_bp.route('/data')
def rtwp_data():
    status = request.args.get('status', 'all')
    limit = int(request.args.get('limit', 500))
    query = get_status_query(status)
    try:
        db = get_db()
        rows = list(db.rtwp.find(query).sort("first_occurred", -1).limit(limit))
        for r in rows:
            r['_id'] = str(r['_id'])
        return jsonify({'data': rows, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
