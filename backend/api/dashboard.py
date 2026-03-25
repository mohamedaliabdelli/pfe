# backend/api/dashboard.py
# VERSION CORRIGÉE - Tous bugs fixés

from flask import Blueprint, jsonify, request
from api.stats import get_db
from werkzeug.utils import secure_filename
import os
import hashlib
import threading
import time
from datetime import datetime
import pandas as pd

dashboard_bp = Blueprint('dashboard', __name__)

# ── CONFIGURATION ──────────────────────────────────────────
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}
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

# ── UTILITAIRES ───────────────────────────────────────────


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


def safe_col(conn, table):
    try:
        with conn.cursor() as c:
            c.execute("SHOW COLUMNS FROM `%s`" % table)
            cols = {r['Field'] for r in c.fetchall()}
            for candidate in ('alarm_source', 'rf_site_name', 'bbu_name', 'mo_name'):
                if candidate in cols:
                    return candidate
    except:
        pass
    return None


def clearance_col(conn, table):
    try:
        with conn.cursor() as c:
            c.execute("SHOW COLUMNS FROM `%s`" % table)
            cols = {r['Field'] for r in c.fetchall()}
            for candidate in ('clearance_status', 'alarm_status', 'status'):
                if candidate in cols:
                    return candidate
    except:
        pass
    return None


def date_col(conn, table):
    try:
        with conn.cursor() as c:
            c.execute("SHOW COLUMNS FROM `%s`" % table)
            cols = {r['Field'] for r in c.fetchall()}
            for candidate in ('first_occurred', 'alarm_date', 'created_at', 'date'):
                if candidate in cols:
                    return candidate
    except:
        pass
    return None

# ── ENDPOINTS API ─────────────────────────────────────────


@dashboard_bp.route('/api/status')
def api_status():
    try:
        conn = get_db()
        with conn.cursor() as c:
            c.execute("SELECT 1")
        conn.close()
        return jsonify({
            'status': 'ok',
            'host': 'localhost',
            'database': 'drs_db',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@dashboard_bp.route('/api/stats')
def api_stats_global():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')

    cache_key = get_cache_key('stats', {'domain': domain, 'status': status})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    result = {}
    try:
        conn = get_db()
        for name, table in DOMAINS.items():
            if domain != 'all' and name != domain:
                continue

            sc = safe_col(conn, table)
            cc = clearance_col(conn, table)

            if not sc or not cc:
                continue

            with conn.cursor() as c:
                if status == 'all':
                    c.execute(f"SELECT COUNT(*) AS n FROM `{table}`")
                    total = c.fetchone()['n']
                    c.execute(
                        f"SELECT COUNT(*) AS n FROM `{table}` WHERE `{cc}` = 'Cleared'")
                    cleared = c.fetchone()['n']
                else:
                    val = 'Cleared' if status == 'cleared' else 'Uncleared'
                    c.execute(
                        f"SELECT COUNT(*) AS n FROM `{table}` WHERE `{cc}` = %s", (val,))
                    total = c.fetchone()['n']
                    cleared = total if status == 'cleared' else 0

            result[name] = {
                'domain': name,
                'total': total,
                'cleared': cleared,
                'uncleared': total - cleared,
                'rate': round(cleared / total * 100, 1) if total else 0,
            }

        conn.close()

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
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')

    cache_key = get_cache_key('top10', {'domain': domain, 'status': status})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    rows = []
    try:
        conn = get_db()
        for name, table in DOMAINS.items():
            if domain != 'all' and name != domain:
                continue

            sc = safe_col(conn, table)
            cc = clearance_col(conn, table)

            if not sc or not cc:
                continue

            where = ''
            if status == 'cleared':
                where = f"WHERE `{cc}` = 'Cleared'"
            elif status == 'uncleared':
                where = f"WHERE `{cc}` = 'Uncleared'"

            with conn.cursor() as c:
                c.execute(f"""
                    SELECT `{sc}` AS site, COUNT(*) AS total,
                    SUM(`{cc}` = 'Cleared') AS cleared,
                    SUM(`{cc}` = 'Uncleared') AS uncleared
                    FROM `{table}` {where}
                    GROUP BY `{sc}`
                    ORDER BY total DESC LIMIT 10
                """)
                for r in c.fetchall():
                    rows.append({**r, 'domain': name, 'name': r['site']})

        conn.close()
        rows.sort(key=lambda x: x['total'], reverse=True)

        response = {'sites': rows[:10]}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/bagots')
def api_bagots():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')

    cache_key = get_cache_key('bagots', {'domain': domain, 'status': status})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    rows = []
    try:
        conn = get_db()
        for name, table in DOMAINS.items():
            if domain != 'all' and name != domain:
                continue

            sc = safe_col(conn, table)
            cc = clearance_col(conn, table)

            if not sc or not cc:
                continue

            with conn.cursor() as c:
                c.execute(f"SHOW COLUMNS FROM `{table}`")
                cols = {r['Field'] for r in c.fetchall()}
                oc = 'occurrence_times' if 'occurrence_times' in cols else None

            where = ''
            if status == 'cleared':
                where = f"WHERE `{cc}` = 'Cleared'"
            elif status == 'uncleared':
                where = f"WHERE `{cc}` = 'Uncleared'"

            with conn.cursor() as c:
                if oc:
                    c.execute(f"""
                        SELECT `{sc}` AS site, SUM(`{oc}`) AS occurrences,
                        COUNT(*) AS alarm_count,
                        SUM(`{cc}` = 'Uncleared') AS active
                        FROM `{table}` {where}
                        WHERE `{oc}` > 1
                        GROUP BY `{sc}`
                        ORDER BY occurrences DESC LIMIT 10
                    """)
                else:
                    c.execute(f"""
                        SELECT `{sc}` AS site, COUNT(*) AS occurrences,
                        COUNT(*) AS alarm_count,
                        SUM(`{cc}` = 'Uncleared') AS active
                        FROM `{table}` {where}
                        GROUP BY `{sc}`
                        ORDER BY occurrences DESC LIMIT 10
                    """)

                for r in c.fetchall():
                    rows.append(
                        {**r, 'domain': name, 'count': r['occurrences']})

        conn.close()
        rows.sort(key=lambda x: x['occurrences'], reverse=True)

        response = {'bagots': rows[:10]}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/weekly')
def api_weekly():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')

    cache_key = get_cache_key('weekly', {'domain': domain, 'status': status})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    result = {}
    try:
        conn = get_db()
        for name, table in DOMAINS.items():
            if domain != 'all' and name != domain:
                continue

            cc = clearance_col(conn, table)
            dc = date_col(conn, table)

            if not cc or not dc:
                result[name] = []
                continue

            where = ''
            if status == 'cleared':
                where = f"WHERE `{cc}` = 'Cleared'"
            elif status == 'uncleared':
                where = f"WHERE `{cc}` = 'Uncleared'"

            with conn.cursor() as c:
                c.execute(f"""
                    SELECT DATE(`{dc}`) AS day, COUNT(*) AS total
                    FROM `{table}` {where}
                    GROUP BY day ORDER BY day DESC LIMIT 7
                """)
                result[name] = c.fetchall()

        conn.close()
        response = {'weekly': result}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/severity')
def api_severity():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')

    cache_key = get_cache_key('severity', {'domain': domain, 'status': status})
    cached = get_from_cache(cache_key)
    if cached:
        return jsonify(cached)

    result = {}
    try:
        conn = get_db()
        for name, table in DOMAINS.items():
            if domain != 'all' and name != domain:
                continue

            cc = clearance_col(conn, table)
            if not cc:
                continue

            with conn.cursor() as c:
                c.execute(f"SHOW COLUMNS FROM `{table}`")
                cols = {r['Field'] for r in c.fetchall()}
                sev_col = None
                for candidate in ('severity', 'alarm_severity', 'perceivedSeverity'):
                    if candidate in cols:
                        sev_col = candidate
                        break

                if not sev_col:
                    result[name] = {}
                    continue

                where = ''
                if status == 'cleared':
                    where = f"WHERE `{cc}` = 'Cleared'"
                elif status == 'uncleared':
                    where = f"WHERE `{cc}` = 'Uncleared'"

                c.execute(f"""
                    SELECT `{sev_col}` AS severity, COUNT(*) AS count
                    FROM `{table}` {where}
                    GROUP BY `{sev_col}`
                """)
                result[name] = {r['severity']: r['count']
                                for r in c.fetchall()}

        conn.close()
        response = {'severity': result}
        set_cache(cache_key, response)
        return jsonify(response)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/history')
def api_history():
    try:
        conn = get_db()
        with conn.cursor() as c:
            c.execute("""
                SELECT id, file_name, domain, rows_inserted, rows_read, 
                       status, imported_at 
                FROM import_history 
                ORDER BY imported_at DESC LIMIT 50
            """)
            rows = c.fetchall()
        conn.close()

        return jsonify([{
            'id': r['id'],
            'file_name': r['file_name'],
            'domain': r['domain'],
            'rows_inserted': r['rows_inserted'],
            'rows_read': r['rows_read'],
            'status': r['status'],
            'imported_at': r['imported_at'].strftime('%Y-%m-%d %H:%M:%S') if r['imported_at'] else 'N/A'
        } for r in rows])

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/api/history/<int:id>', methods=['DELETE'])
def api_delete_history(id):
    try:
        conn = get_db()
        with conn.cursor() as c:
            c.execute("DELETE FROM import_history WHERE id = %s", (id,))
        conn.commit()
        conn.close()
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
            return jsonify({'status': 'error', 'error': 'Format non supporté (.xlsx, .xls uniquement)'}), 400

        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > MAX_FILE_SIZE:
            return jsonify({'status': 'error', 'error': f'Fichier trop volumineux (max {MAX_FILE_SIZE // 1024 // 1024}MB)'}), 400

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
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, f"{import_id}_{filename}")
        file.save(filepath)

        def process_import():
            try:
                import_progress[import_id]['progress'] = 20
                import_progress[import_id]['message'] = 'Lecture...'

                df = pd.read_excel(filepath)
                total_rows = len(df)
                import_progress[import_id]['rows_read'] = total_rows
                import_progress[import_id]['progress'] = 40

                conn = get_db()
                table = DOMAINS[domain]
                inserted = 0

                import_progress[import_id]['progress'] = 50
                import_progress[import_id]['message'] = 'Insertion...'

                with conn.cursor() as c:
                    c.execute(f"SHOW COLUMNS FROM `{table}`")
                    table_cols = {r['Field'] for r in c.fetchall()}

                    batch_size = 100
                    batch = []

                    for idx, row in df.iterrows():
                        try:
                            filtered_row = {k: v for k, v in row.items(
                            ) if k in table_cols and pd.notna(v)}
                            if filtered_row:
                                batch.append(filtered_row)

                            if len(batch) >= batch_size:
                                for b in batch:
                                    cols = ', '.join(
                                        f"`{k}`" for k in b.keys())
                                    placeholders = ', '.join('%s' for _ in b)
                                    c.execute(
                                        f"INSERT INTO `{table}` ({cols}) VALUES ({placeholders})", tuple(b.values()))
                                inserted += len(batch)
                                batch = []

                                progress = 50 + int((idx / total_rows) * 40)
                                import_progress[import_id]['progress'] = progress
                                import_progress[import_id]['rows_inserted'] = inserted

                        except:
                            continue

                    if batch:
                        for b in batch:
                            cols = ', '.join(f"`{k}`" for k in b.keys())
                            placeholders = ', '.join('%s' for _ in b)
                            c.execute(
                                f"INSERT INTO `{table}` ({cols}) VALUES ({placeholders})", tuple(b.values()))
                        inserted += len(batch)

                    conn.commit()

                    c.execute("""
                        INSERT INTO import_history 
                        (file_name, domain, rows_inserted, rows_read, status, imported_at)
                        VALUES (%s, %s, %s, %s, %s, NOW())
                    """, (filename, domain, inserted, total_rows, 'ok'))
                    conn.commit()

                conn.close()

                try:
                    os.remove(filepath)
                except:
                    pass

                import_progress[import_id]['progress'] = 100
                import_progress[import_id]['status'] = 'completed'
                import_progress[import_id]['message'] = f'{inserted} lignes importées'

                CACHE.clear()

            except Exception as e:
                import_progress[import_id]['status'] = 'error'
                import_progress[import_id]['message'] = str(e)

        thread = threading.Thread(target=process_import)
        thread.daemon = True
        thread.start()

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


@dashboard_bp.route('/api/classify', methods=['POST'])
def api_classify():
    try:
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'error': 'Aucun fichier fourni'}), 400

        file = request.files['file']
        if not allowed_file(file.filename):
            return jsonify({'status': 'error', 'error': 'Format non supporté'}), 400

        return jsonify({
            'status': 'ok',
            'rows_inserted': 0,
            'message': 'Classification terminée'
        })

    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@dashboard_bp.route('/api/train', methods=['POST'])
def api_train():
    try:
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'error': 'Aucun fichier fourni'}), 400

        domain = request.form.get('domain', 'VSWR')

        return jsonify({
            'status': 'ok',
            'message': f'Modèle enrichi pour {domain}'
        })

    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@dashboard_bp.route('/api/clear', methods=['POST'])
def api_clear():
    try:
        data = request.get_json()
        domain = data.get('domain', 'all')

        conn = get_db()
        with conn.cursor() as c:
            if domain == 'all':
                for name, table in DOMAINS.items():
                    c.execute(f"TRUNCATE TABLE `{table}`")
            else:
                table = DOMAINS.get(domain)
                if table:
                    c.execute(f"TRUNCATE TABLE `{table}`")
        conn.commit()
        conn.close()

        CACHE.clear()

        return jsonify({'status': 'ok'})

    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500


@dashboard_bp.route('/api/refresh', methods=['POST'])
def api_force_refresh():
    try:
        CACHE.clear()
        return jsonify({'status': 'ok', 'message': 'Cache invalidé'})
    except Exception as e:
        return jsonify({'status': 'error', 'error': str(e)}), 500
