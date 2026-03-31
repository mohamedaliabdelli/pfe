"""backend/api/vswr.py"""
from flask import Blueprint, jsonify, request, current_app
from api.stats import get_status_query

vswr_bp = Blueprint('vswr', __name__)

def get_db():
    return current_app.config['DB']

@vswr_bp.route('/data')
def vswr_data():
    status = request.args.get('status', 'all')
    limit = int(request.args.get('limit', 500))
    query = get_status_query(status)
    try:
        db = get_db()
        rows = list(db.vswr.find(query).sort("first_occurred", -1).limit(limit))
        # Nettoyage de l'ID pour JSON
        for r in rows:
            r['_id'] = str(r['_id'])
        return jsonify({'data': rows, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@vswr_bp.route('/stats')
def vswr_stats():
    try:
        db = get_db()
        total = db.vswr.count_documents({})
        cleared = db.vswr.count_documents({"clearance_status": "Cleared"})
        
        pipeline = [
            {"$group": {"_id": "$name", "cnt": {"$sum": 1}}},
            {"$sort": {"cnt": -1}},
            {"$limit": 10}
        ]
        top10_results = list(db.vswr.aggregate(pipeline))
        top10 = [{"name": r["_id"] or "Inconnu", "cnt": r["cnt"]} for r in top10_results]
        
        return jsonify({
            'total': total, 
            'cleared': cleared, 
            'uncleared': total - cleared,
            'rate': round(cleared / total * 100, 1) if total > 0 else 0, 
            'top10': top10
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
