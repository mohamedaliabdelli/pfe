from classifier import get_classifier, enrich_from_file, reset_classifier, DOMAIN_KNOWLEDGE
import os
import sys
import openpyxl
import pymysql
from flask import Blueprint, request, jsonify, current_app
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(__file__), '..', '..', 'ml')))

classify_bp = Blueprint('classify', __name__)

DOMAIN_TABLE = {
    "VSWR":           "vswr",
    "Clock":          "clock",
    "RTWP":           "rtwp",
    "ENV":            "alarmes_environnement",
    "Impact Service": "impact_service",
}

# ── Conversion date ──────────────────────────────────────


def parse_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.strftime('%Y-%m-%d %H:%M:%S')
    s = str(val).strip()
    if not s or s in ('-', 'None', ''):
        return None
    for fmt in (
        '%d/%m/%Y %H:%M:%S',   # format Orange Tunisie
        '%d/%m/%Y %H:%M',
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%dT%H:%M:%S',
        '%m/%d/%Y %H:%M:%S',
        '%d-%m-%Y %H:%M:%S',
    ):
        try:
            return datetime.strptime(s, fmt).strftime('%Y-%m-%d %H:%M:%S')
        except:
            pass
    return None

# ── Lecture fichier Excel ────────────────────────────────


def read_alarm_file(filepath):
    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    ws = wb.active
    headers = None
    header_row = 6

    # Chercher la ligne qui contient Severity et Name
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True)):
        vals = [str(v).strip() if v else '' for v in row]
        if 'Severity' in vals and 'Name' in vals:
            headers = vals
            header_row = i + 1
            break

    if not headers:
        wb.close()
        return []

    # Index des colonnes avec strip pour eviter les espaces
    col = {}
    for i, h in enumerate(headers):
        col[h.strip()] = i

    def get(row, name, default=None):
        idx = col.get(name)
        if idx is None:
            idx = col.get(name.strip())
        if idx is None:
            return default
        if idx >= len(row):
            return default
        v = row[idx]
        if v is None:
            return default
        s = str(v).strip()
        return default if s in ('', '-', 'None') else s

    rows = []
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if not any(row):
            continue

        name = get(row, 'Name')
        if not name:
            continue

        alarm = {
            'severity':               get(row, 'Severity'),
            'alarm_source':           get(row, 'Alarm Source'),
            'name':                   name,
            'last_occurred':          parse_date(get(row, 'Last Occurred (NT)')),
            'cleared_on':             parse_date(get(row, 'Cleared On (NT)')),
            'first_occurred':         parse_date(get(row, 'First Occurred (NT)')),
            'location_information':   get(row, 'Location Information'),
            'comment':                get(row, 'Comment'),
            'mo_name':                get(row, 'MO Name'),
            'occurrence_times':       get(row, 'Occurrence Times', '1'),
            'alarm_id':               get(row, 'Alarm ID'),
            'clearance_status':       get(row, 'Clearance Status', 'Uncleared'),
            'rru_name':               get(row, 'RRU Name'),
            'bbu_name':               get(row, 'BBU Name'),
            'rf_site_name':           get(row, 'RF Site Name'),
            'cell_name':              get(row, 'CELL Name'),
            'ne_type':                get(row, 'NE Type'),
            'alarm_type':             get(row, 'Type'),
            'additional_information': get(row, 'Additional Information'),
            'source_system':          get(row, 'Source System'),
        }
        rows.append(alarm)

    wb.close()
    return rows

# ── Connexion MySQL ──────────────────────────────────────


def get_db():
    cfg = current_app.config.get('DB', {})
    return pymysql.connect(
        host=cfg.get('host', 'localhost'),
        port=int(cfg.get('port', 3306)),
        user=cfg.get('user', 'root'),
        password=cfg.get('password', ''),
        database=cfg.get('database', 'incidents_reseau'),
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

# ── Insertion MySQL ──────────────────────────────────────


def insert_alarms(conn, table, alarms):
    if not alarms:
        return 0, 0
    inserted = 0
    errors = 0

    sql = (
        "INSERT INTO `" + table + "` ("
        "severity, alarm_source, name, last_occurred, cleared_on, "
        "first_occurred, location_information, comment, mo_name, "
        "occurrence_times, alarm_id, clearance_status, rru_name, "
        "bbu_name, rf_site_name, cell_name, ne_type, alarm_type, "
        "additional_information, source_system"
        ") VALUES ("
        "%(severity)s, %(alarm_source)s, %(name)s, %(last_occurred)s, "
        "%(cleared_on)s, %(first_occurred)s, %(location_information)s, "
        "%(comment)s, %(mo_name)s, %(occurrence_times)s, %(alarm_id)s, "
        "%(clearance_status)s, %(rru_name)s, %(bbu_name)s, "
        "%(rf_site_name)s, %(cell_name)s, %(ne_type)s, %(alarm_type)s, "
        "%(additional_information)s, %(source_system)s)"
    )

    with conn.cursor() as cur:
        for alarm in alarms:
            try:
                cur.execute(sql, alarm)
                inserted += 1
            except Exception as e:
                print(f"[ERREUR INSERT] {table} : {e}")
                print(
                    f"[DATA] name={alarm.get('name')} first={alarm.get('first_occurred')}")
                errors += 1

    conn.commit()
    return inserted, errors

# ── Log import — utilise les vraies colonnes de import_history ──


def log_import(conn, filename, domain, rows_read, rows_inserted, rows_error, status):
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO import_history "
                "(file_name, domain, db_table, rows_read, rows_inserted, status, imported_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    filename,
                    domain,
                    DOMAIN_TABLE.get(domain, 'AUTO'),
                    rows_read,
                    rows_inserted,
                    'success' if rows_error == 0 else 'partial',
                    datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                )
            )
        conn.commit()
    except Exception as e:
        print(f"[ERREUR LOG] {e}")

# ── ROUTE : Classification automatique ──────────────────


@classify_bp.route('/api/classify', methods=['POST'])
def classify_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier fourni'}), 400

    f = request.files['file']
    if not f.filename:
        return jsonify({'error': 'Fichier vide'}), 400

    tmp_path = os.path.join(
        os.environ.get('TEMP', os.environ.get('TMP', '/tmp')),
        'drs_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.xlsx'
    )
    f.save(tmp_path)

    try:
        alarms = read_alarm_file(tmp_path)
        if not alarms:
            return jsonify({'error': 'Aucune alarme trouvee dans le fichier'}), 400

        clf = get_classifier()
        by_domain = {d: [] for d in DOMAIN_TABLE}

        for alarm in alarms:
            domain, confidence, method = clf.classify(
                alarm.get('name'),
                alarm.get('alarm_type'),
                alarm.get('additional_information')
            )
            alarm['_confidence'] = confidence
            if domain in by_domain:
                by_domain[domain].append(alarm)

        conn = get_db()
        results = []
        total_inserted = 0
        total_errors = 0

        for domain, domain_alarms in by_domain.items():
            if not domain_alarms:
                continue
            table = DOMAIN_TABLE[domain]
            ins, err = insert_alarms(conn, table, domain_alarms)
            total_inserted += ins
            total_errors += err
            avg_conf = round(
                sum(a['_confidence']
                    for a in domain_alarms) / len(domain_alarms), 1
            )
            results.append({
                'domain':   domain,
                'table':    table,
                'count':    len(domain_alarms),
                'inserted': ins,
                'errors':   err,
                'avg_conf': avg_conf,
            })
            # Log par domaine
            log_import(conn, f.filename, domain,
                       len(domain_alarms), ins, err,
                       'success' if err == 0 else 'partial')

        conn.close()

        res = {
            'status':        'ok',
            'message':       str(total_inserted) + ' alarmes importees',
            'rows_total':    len(alarms),
            'rows_inserted': total_inserted,
            'rows_error':    total_errors,
            'by_domain':     results,
        }
        print(f"<<< 200 OK: {total_inserted} rows inserted")
        return jsonify(res)

    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

# ── ROUTE : Enrichissement ───────────────────────────────


@classify_bp.route('/api/train', methods=['POST'])
def train_domain():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier fourni'}), 400

    domain = request.form.get('domain')
    if not domain or domain not in DOMAIN_TABLE:
        return jsonify({'error': 'Domaine invalide'}), 400

    f = request.files['file']
    tmp_path = os.path.join(
        os.environ.get('TEMP', os.environ.get('TMP', '/tmp')),
        'drs_train_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.xlsx'
    )
    f.save(tmp_path)

    try:
        count = enrich_from_file(tmp_path, domain)
        reset_classifier()
        return jsonify({
            'status':  'ok',
            'domain':  domain,
            'message': str(count) + ' alarmes ajoutees au domaine ' + domain,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

# ── ROUTE : Statut ───────────────────────────────────────


@classify_bp.route('/api/classify/status', methods=['GET'])
def classify_status():
    summary = {}
    for domain, data in DOMAIN_KNOWLEDGE.items():
        summary[domain] = {
            'alarm_names': len(data['names']),
            'keywords':    len(data['keywords']),
        }
    return jsonify({'status': 'ok', 'domains': summary, 'ready': True})
