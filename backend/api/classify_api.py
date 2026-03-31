# isort: skip_file
from ml.classifier import get_classifier, enrich_from_file, reset_classifier, DOMAIN_KNOWLEDGE
import openpyxl
from pymongo import MongoClient
from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
import os
import sys
sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..')))

classify_bp = Blueprint('classify', __name__)

DOMAIN_TABLE = {
    "VSWR":           "vswr",
    "Clock":          "clock",
    "RTWP":           "rtwp",
    "ENV":            "alarmes_environnement",
    "Impact Service": "impact_service",
}


def parse_date(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val.strftime('%Y-%m-%d %H:%M:%S')
    s = str(val).strip()
    if not s or s in ('-', 'None', ''):
        return None
    for fmt in (
        '%d/%m/%Y %H:%M:%S',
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


def read_alarm_file(filepath):
    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    ws = wb.active
    headers = None
    header_row = 6

    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True)):
        vals = [str(v).strip() if v else '' for v in row]
        if 'Severity' in vals and 'Name' in vals:
            headers = vals
            header_row = i + 1
            break

    if not headers:
        wb.close()
        return []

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


def get_db():
    return current_app.config.get('DB')


def insert_alarms(db, table, alarms):
    if not alarms:
        return 0, 0
    try:
        docs = []
        for a in alarms:
            doc = a.copy()
            if '_confidence' in doc:
                del doc['_confidence']
            docs.append(doc)
        res = db[table].insert_many(docs, ordered=False)
        inserted = len(res.inserted_ids)
        errors = len(docs) - inserted
        return inserted, errors
    except Exception as e:
        if hasattr(e, 'details') and 'nInserted' in e.details:
            ins = e.details['nInserted']
            return ins, len(alarms) - ins
        return 0, len(alarms)


def log_import(db, filename, domain, rows_read, rows_inserted, rows_error, status):
    try:
        db.import_history.insert_one({
            'file_name':      filename,
            'domain':         domain,
            'db_table':       DOMAIN_TABLE.get(domain, 'AUTO'),
            'rows_read':      rows_read,
            'rows_inserted':  rows_inserted,
            'status':         'success' if rows_error == 0 else 'partial',
            'imported_at':    datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    except Exception as e:
        print(f"[ERREUR LOG] {e}")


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

        db = get_db()
        results = []
        total_inserted = 0
        total_errors = 0

        for domain, domain_alarms in by_domain.items():
            if not domain_alarms:
                continue
            table = DOMAIN_TABLE[domain]
            ins, err = insert_alarms(db, table, domain_alarms)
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
            log_import(db, f.filename, domain,
                       len(domain_alarms), ins, err,
                       'success' if err == 0 else 'partial')

        return jsonify({
            'status':        'ok',
            'message':       str(total_inserted) + ' alarmes importees',
            'rows_total':    len(alarms),
            'rows_inserted': total_inserted,
            'rows_error':    total_errors,
            'by_domain':     results,
        })

    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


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


@classify_bp.route('/api/classify/status', methods=['GET'])
def classify_status():
    summary = {}
    for domain, data in DOMAIN_KNOWLEDGE.items():
        summary[domain] = {
            'alarm_names': len(data['names']),
            'keywords':    len(data['keywords']),
        }
    return jsonify({'status': 'ok', 'domains': summary, 'ready': True})
