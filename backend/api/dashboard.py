from flask import Blueprint, jsonify, request, current_app
from werkzeug.utils import secure_filename
import os
import hashlib
import threading
import time
from datetime import datetime
import pandas as pd

dashboard_bp = Blueprint('dashboard', __name__)

# config
ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}
MAX_FILE_SIZE = 50 * 1024 * 1024
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '..', 'uploads')
CACHE = {}
CACHE_DURATION = 30

import_progress = {}

DOMAINS = {
    'VSWR': 'vswr',
    'Clock': 'clock',
    'RTWP': 'rtwp',
    'ENV': 'alarmes_environnement',
    'Impact Service': 'impact_service',
}

# users


def get_db():
    return current_app.config['DB']


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_cache_key(prefix, params):
    key_str = f"{prefix}:{str(sorted(params.items()))}"
    return hashlib.md5(key_str.encode()).hexdigest()


def get_from_cache(key):
    if key in CACHE:
        data, timestamp = CACHE[key]
        if time.time() - timestamp < CACHE_DURATION:
            return data
        del CACHE[key]
    return None


def set_cache(key, data):
    CACHE[key] = (data, time.time())


def get_status_query(status):
    """Génère le filtre MongoDB pour le statut"""
    if status == 'cleared':
        return {"clearance_status": "Cleared"}
    elif status == 'uncleared':
        return {"clearance_status": "Uncleared"}
    return {}

# ── ENDPOINTS API ─────────────────────────────────────────


@dashboard_bp.route('/api/status')
def api_status():
    try:
        db = get_db()
        db.command('ping')
        return jsonify({
            'status': 'ok',
            'database': 'MongoDB',
            'collection_count': len(db.list_collection_names()),
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@dashboard_bp.route('/api/stats')
def api_stats_global():
    domain_filter = request.args.get('domain', 'all')
    status_filter = request.args.get('status', 'all')

    cache_key = get_cache_key(
        'stats', {'domain': domain_filter, 'status': status_filter})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    db = get_db()
    result = {}
    try:
        for name, collection_name in DOMAINS.items():
            if domain_filter != 'all' and name != domain_filter:
                continue

            query = get_status_query(status_filter)
            total = db[collection_name].count_documents(query)

            # Pour le taux de résolution, on a besoin du nombre de cleared VS total
            cleared_query = query.copy()
            cleared_query["clearance_status"] = "Cleared"
            cleared = db[collection_name].count_documents(cleared_query)

            result[name] = {
                'domain': name,
                'total': total,
                'cleared': cleared,
                'uncleared': total - cleared,
                'rate': round(cleared / total * 100, 1) if total else 0,
            }

        grand_total = sum(v['total'] for v in result.values())
        grand_cleared = sum(v['cleared'] for v in result.values())
        grand_uncleared = sum(v['uncleared'] for v in result.values())

        response = {
            'domains': result,
            'total': grand_total,
            'cleared': grand_cleared,
            'uncleared': grand_uncleared,
            'rate': round(grand_cleared / grand_total * 100, 1) if grand_total else 0,
        }

        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/top10')
def api_top10():
    domain_filter = request.args.get('domain', 'all')
    status_filter = request.args.get('status', 'all')

    cache_key = get_cache_key(
        'top10', {'domain': domain_filter, 'status': status_filter})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    db = get_db()
    all_sites = []
    try:
        for name, collection_name in DOMAINS.items():
            if domain_filter != 'all' and name != domain_filter:
                continue

            query = get_status_query(status_filter)
            pipeline = [
                {"$match": query},
                {"$group": {
                    "_id": "$rf_site_name",
                    "total": {"$sum": 1},
                    "cleared": {"$sum": {"$cond": [{"$eq": ["$clearance_status", "Cleared"]}, 1, 0]}},
                    "uncleared": {"$sum": {"$cond": [{"$eq": ["$clearance_status", "Uncleared"]}, 1, 0]}}
                }},
                {"$sort": {"total": -1}},
                {"$limit": 10}
            ]

            results = list(db[collection_name].aggregate(pipeline))
            for r in results:
                all_sites.append({
                    'site': r['_id'] or "Inconnu",
                    'name': r['_id'] or "Inconnu",
                    'total': r['total'],
                    'cleared': r['cleared'],
                    'uncleared': r['uncleared'],
                    'domain': name
                })

        all_sites.sort(key=lambda x: x['total'], reverse=True)
        response = {'sites': all_sites[:10]}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/bagots')
def api_bagots():
    domain_filter = request.args.get('domain', 'all')
    status_filter = request.args.get('status', 'all')

    cache_key = get_cache_key(
        'bagots', {'domain': domain_filter, 'status': status_filter})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    db = get_db()
    bagots_list = []
    try:
        for name, collection_name in DOMAINS.items():
            if domain_filter != 'all' and name != domain_filter:
                continue

            query = get_status_query(status_filter)
            pipeline = [
                {"$match": query},
                {"$group": {
                    "_id": "$name",
                    "occurrences": {"$sum": {"$toInt": {"$ifNull": ["$occurrence_times", 1]}}},
                    "alarm_count": {"$sum": 1},
                    "active": {"$sum": {"$cond": [{"$eq": ["$clearance_status", "Uncleared"]}, 1, 0]}}
                }},
                {"$match": {"occurrences": {"$gt": 1}}},
                {"$sort": {"occurrences": -1}},
                {"$limit": 10}
            ]

            results = list(db[collection_name].aggregate(pipeline))
            for r in results:
                bagots_list.append({
                    'site': r['_id'] or "Inconnu",
                    'occurrences': r['occurrences'],
                    'alarm_count': r['alarm_count'],
                    'active': r['active'],
                    'domain': name,
                    'count': r['occurrences']
                })

        bagots_list.sort(key=lambda x: x['occurrences'], reverse=True)
        response = {'bagots': bagots_list[:10]}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/weekly')
def api_weekly():
    domain_filter = request.args.get('domain', 'all')
    status_filter = request.args.get('status', 'all')

    cache_key = get_cache_key(
        'weekly', {'domain': domain_filter, 'status': status_filter})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    db = get_db()
    result = {}
    try:
        for name, collection_name in DOMAINS.items():
            if domain_filter != 'all' and name != domain_filter:
                continue

            query = get_status_query(status_filter)
            pipeline = [
                {"$match": query},
                {"$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$first_occurred"}},
                    "total": {"$sum": 1}
                }},
                {"$sort": {"_id": -1}},
                {"$limit": 7}
            ]

            days = list(db[collection_name].aggregate(pipeline))
            result[name] = [{"day": d["_id"], "total": d["total"]}
                            for d in days]

        response = {'weekly': result}
        set_cache(cache_key, response)
        return jsonify(response)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/severity')
def api_severity():
    domain_filter = request.args.get('domain', 'all')
    status_filter = request.args.get('status', 'all')

    cache_key = get_cache_key(
        'severity', {'domain': domain_filter, 'status': status_filter})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    db = get_db()
    result = {}
    try:
        for name, collection_name in DOMAINS.items():
            if domain_filter != 'all' and name != domain_filter:
                continue

            query = get_status_query(status_filter)
            pipeline = [
                {"$match": query},
                {"$group": {
                    "_id": "$severity",
                    "count": {"$sum": 1}
                }}
            ]

            counts = list(db[collection_name].aggregate(pipeline))
            result[name] = {c["_id"] if c["_id"]
                            else "Indéfini": c["count"] for c in counts}

        response = {'severity': result}
        set_cache(cache_key, response)
        return jsonify(response)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/history')
def api_history():
    try:
        db = get_db()
        rows = list(db.import_history.find().sort("imported_at", -1).limit(50))

        return jsonify([{
            'id': str(r['_id']),
            'file_name': r.get('file_name'),
            'domain': r.get('domain'),
            'rows_inserted': r.get('rows_inserted'),
            'rows_read': r.get('rows_read'),
            'status': r.get('status'),
            'imported_at': r['imported_at'].strftime('%Y-%m-%d %H:%M:%S') if r.get('imported_at') else 'N/A'
        } for r in rows])
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/history/<id>', methods=['DELETE'])
def api_delete_history(id):
    try:
        from bson.objectid import ObjectId
        db = get_db()
        db.import_history.delete_one({"_id": ObjectId(id)})
        CACHE.clear()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/import', methods=['POST'])
def api_import():
    try:
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'error': 'Aucun fichier fourni'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'status': 'error', 'error': 'Nom de fichier vide'}), 400

        if not allowed_file(file.filename):
            return jsonify({'status': 'error', 'error': 'Format non supporté'}), 400

        domain = request.form.get('domain', 'VSWR')
        if domain not in DOMAINS:
            return jsonify({'status': 'error', 'error': 'Domaine invalide'}), 400

        import_id = hashlib.md5(
            f"{file.filename}{time.time()}".encode()).hexdigest()[:8]
        import_progress[import_id] = {
            'status': 'processing',
            'progress': 0,
            'message': 'Validation...',
            'rows_read': 0,
            'rows_inserted': 0
        }

        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        filepath = os.path.join(
            UPLOAD_FOLDER, f"{import_id}_{secure_filename(file.filename)}")
        file.save(filepath)

        def process_import():
            try:
                import_progress[import_id]['progress'] = 20
                import_progress[import_id]['message'] = 'Lecture...'

                if filepath.endswith('.csv'):
                    df = pd.read_csv(filepath)
                else:
                    df = pd.read_excel(filepath)

                total_rows = len(df)
                import_progress[import_id]['rows_read'] = total_rows
                import_progress[import_id]['progress'] = 40

                db = get_db()
                collection = db[DOMAINS[domain]]

                # Conversion des dates
                date_cols = ['first_occurred', 'last_occurred',
                             'cleared_on', 'received_on']
                for col in date_cols:
                    if col in df.columns:
                        df[col] = pd.to_datetime(df[col], errors='coerce')

                # Préparation des documents
                records = df.to_dict('records')
                # Nettoyage des NaN pour MongoDB
                clean_records = []
                for rec in records:
                    clean_rec = {k: (None if pd.isna(v) else v)
                                 for k, v in rec.items()}
                    clean_records.append(clean_rec)

                import_progress[import_id]['progress'] = 60
                import_progress[import_id]['message'] = 'Insertion...'

                if clean_records:
                    collection.insert_many(clean_records)

                inserted = len(clean_records)

                db.import_history.insert_one({
                    'file_name': file.filename,
                    'domain': domain,
                    'rows_inserted': inserted,
                    'rows_read': total_rows,
                    'status': 'ok',
                    'imported_at': datetime.now()
                })

                import_progress[import_id]['progress'] = 100
                import_progress[import_id]['status'] = 'completed'
                import_progress[import_id]['message'] = f'{inserted} lignes importées'
                CACHE.clear()

                try:
                    os.remove(filepath)
                except:
                    pass

            except Exception as e:
                import_progress[import_id]['status'] = 'error'
                import_progress[import_id]['message'] = str(e)

        threading.Thread(target=process_import, daemon=True).start()

        return jsonify({
            'status': 'processing',
            'import_id': import_id,
            'message': 'Import en cours...'
        })

    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@dashboard_bp.route('/api/import/progress/<import_id>')
def api_import_progress(import_id):
    if import_id in import_progress:
        return jsonify(import_progress[import_id])
    return jsonify({'status': 'not_found'}), 404


@dashboard_bp.route('/api/clear', methods=['POST'])
def api_clear():
    try:
        data = request.get_json()
        domain = data.get('domain', 'all')
        db = get_db()

        if domain == 'all':
            for name, coll in DOMAINS.items():
                db[coll].delete_many({})
        else:
            coll = DOMAINS.get(domain)
            if coll:
                db[coll].delete_many({})

        CACHE.clear()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@dashboard_bp.route('/api/refresh', methods=['POST'])
def api_force_refresh():
    CACHE.clear()
    return jsonify({'status': 'ok', 'message': 'Cache invalidé'})
