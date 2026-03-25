"""backend/api/rtwp.py"""
from flask import Blueprint, jsonify, request
from api.stats import get_db, status_where, serialize

rtwp_bp = Blueprint('rtwp', __name__)


@rtwp_bp.route('/data')
def rtwp_data():
    status = request.args.get('status', 'all')
    limit = int(request.args.get('limit', 500))
    sw = status_where(status)
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                f"SELECT * FROM `rtwp` WHERE 1=1 {sw} ORDER BY first_occurred DESC LIMIT %s", (limit,))
            rows = [serialize(r) for r in cur.fetchall()]
        db.close()
        return jsonify({'data': rows, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
