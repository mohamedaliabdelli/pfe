"""backend/api/vswr.py"""
from flask import Blueprint, jsonify, request
from api.stats import get_db, status_where, serialize

vswr_bp = Blueprint('vswr', __name__)


@vswr_bp.route('/data')
def vswr_data():
    status = request.args.get('status', 'all')
    limit = int(request.args.get('limit', 500))
    sw = status_where(status)
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                f"SELECT * FROM vswr WHERE 1=1 {sw} ORDER BY first_occurred DESC LIMIT %s", (limit,))
            rows = [serialize(r) for r in cur.fetchall()]
        db.close()
        return jsonify({'data': rows, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@vswr_bp.route('/stats')
def vswr_stats():
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM vswr")
            total = cur.fetchone()['total']
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM vswr WHERE LOWER(clearance_status)='cleared'")
            cleared = cur.fetchone()['cnt']
            cur.execute(
                "SELECT `name`, COUNT(*) AS cnt FROM vswr GROUP BY `name` ORDER BY cnt DESC LIMIT 10")
            top10 = cur.fetchall()
        db.close()
        return jsonify({'total': total, 'cleared': cleared, 'uncleared': total-cleared,
                        'rate': round(cleared/total*100, 1) if total > 0 else 0, 'top10': top10})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
