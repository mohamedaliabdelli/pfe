"""
backend/api/stats.py  —  DRS 003
Colonnes réelles du schéma :
  clearance_status  → Cleared / Uncleared
  name              → nom alarme
  alarm_type        → type alarme
  alarm_source / rf_site_name / bbu_name → site
  first_occurred    → date
  severity          → Critical / Major / Minor / Warning
  occurrence_times  → nombre occurrences
"""

import sys as _sys
import os
import json
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request
import pymysql
import pandas as pd
from io import BytesIO

stats_bp = Blueprint('stats', __name__)

# ── Mapping domaine ↔ table ──────────────────────────────────
DOMAIN_TABLE = {
    'VSWR':           'vswr',
    'Clock':          'clock',
    'RTWP':           'rtwp',
    'ENV':            'alarmes_environnement',
    'Impact Service': 'impact_service',
}
ALL_TABLES = list(DOMAIN_TABLE.values())
TABLE_DOMAIN = {v: k for k, v in DOMAIN_TABLE.items()}

CLEARED_SQL = "LOWER(clearance_status) = 'cleared'"
UNCLEARED_SQL = "LOWER(clearance_status) != 'cleared'"

# ── Toutes les variantes possibles de noms de colonnes Excel ──
# Couvre : snake_case, Title Case, UPPER, avec/sans espaces
COL_MAP = {
    'alarm_type': [
        'alarm_type', 'alarm type', 'Alarm Type', 'ALARM TYPE', 'AlarmType',
        'type', 'Type', 'TYPE', 'alarm_category', 'AlarmCategory',
    ],
    'severity': [
        'severity', 'Severity', 'SEVERITY', 'severite', 'Severite', 'sévérité',
        'level', 'Level', 'LEVEL', 'priorite', 'priority', 'Priority',
    ],
    'alarm_source': [
        'alarm_source', 'alarm source', 'Alarm Source', 'ALARM SOURCE', 'AlarmSource',
        'source', 'Source', 'SOURCE', 'ne', 'NE', 'noeud', 'Noeud',
    ],
    'comment': [
        'comment', 'Comment', 'COMMENT', 'comments', 'Comments', 'commentaire',
        'Commentaire', 'remarque', 'Remarque',
    ],
    'name': [
        'name', 'Name', 'NAME', 'alarm_name', 'alarm name', 'Alarm Name',
        'ALARM NAME', 'AlarmName', 'nom', 'Nom', 'NOM', 'alarme', 'Alarme',
        'alarm', 'Alarm', 'ALARM',
    ],
    'last_occurred': [
        'last_occurred', 'last occurred', 'Last Occurred', 'LAST OCCURRED',
        'LastOccurred', 'last_occur', 'derniere_occurrence', 'DerniereOccurrence',
    ],
    'cleared_on': [
        'cleared_on', 'cleared on', 'Cleared On', 'CLEARED ON', 'ClearedOn',
        'cleared_date', 'date_effacement', 'DateEffacement',
    ],
    'location_information': [
        'location_information', 'location information', 'Location Information',
        'LOCATION INFORMATION', 'LocationInformation', 'location', 'Location',
        'localisation', 'Localisation',
    ],
    'ne_type': [
        'ne_type', 'ne type', 'Ne Type', 'NE TYPE', 'NeType', 'type_ne',
        'TypeNe', 'NE Type',
    ],
    'mo_name': [
        'mo_name', 'mo name', 'Mo Name', 'MO NAME', 'MoName', 'mo', 'MO',
    ],
    'occurrence_times': [
        'occurrence_times', 'occurrence times', 'Occurrence Times',
        'OCCURRENCE TIMES', 'OccurrenceTimes', 'occurrences', 'Occurrences',
        'occur_times', 'times', 'Times', 'nb_occurrences', 'NbOccurrences',
        'count', 'Count', 'occurrence', 'Occurrence',
    ],
    'first_occurred': [
        'first_occurred', 'first occurred', 'First Occurred', 'FIRST OCCURRED',
        'FirstOccurred', 'first_occur', 'date', 'Date', 'DATE',
        'premiere_occurrence', 'PremiereOccurrence', 'alarm_date', 'AlarmDate',
        'start_time', 'StartTime', 'start_date', 'StartDate',
        'raised_time', 'RaisedTime', 'time', 'Time', 'datetime', 'DateTime',
    ],
    'alarm_id': [
        'alarm_id', 'alarm id', 'Alarm ID', 'ALARM ID', 'AlarmId', 'AlarmID',
        'id_alarme', 'IdAlarme', 'alarm_serial', 'AlarmSerial',
    ],
    'acknowledged_on': [
        'acknowledged_on', 'acknowledged on', 'Acknowledged On',
        'ACKNOWLEDGED ON', 'AcknowledgedOn', 'ack_date', 'AckDate', 'ack_on',
    ],
    'cleared_by': [
        'cleared_by', 'cleared by', 'Cleared By', 'CLEARED BY', 'ClearedBy',
        'efface_par', 'EffacePar',
    ],
    'acknowledged_by': [
        'acknowledged_by', 'acknowledged by', 'Acknowledged By',
        'ACKNOWLEDGED BY', 'AcknowledgedBy', 'acquitte_par', 'AcquittePar',
    ],
    'clearance_status': [
        'clearance_status', 'clearance status', 'Clearance Status',
        'CLEARANCE STATUS', 'ClearanceStatus', 'statut', 'Statut', 'STATUS',
        'status', 'Status', 'etat', 'Etat', 'cleared', 'Cleared', 'CLEARED',
        'alarm_status', 'AlarmStatus', 'alarm status', 'Alarm Status',
    ],
    'acknowledgement_status': [
        'acknowledgement_status', 'acknowledgement status',
        'Acknowledgement Status', 'ACKNOWLEDGEMENT STATUS',
        'AcknowledgementStatus', 'ack_status', 'AckStatus',
    ],
    'source_system': [
        'source_system', 'source system', 'Source System', 'SOURCE SYSTEM',
        'SourceSystem', 'systeme_source', 'SystemeSource',
    ],
    'rru_name': [
        'rru_name', 'rru name', 'RRU Name', 'RRU NAME', 'RruName', 'rru', 'RRU',
    ],
    'rf_site_name': [
        'rf_site_name', 'rf site name', 'RF Site Name', 'RF SITE NAME',
        'RfSiteName', 'rf_site', 'RfSite', 'site', 'Site', 'SITE',
        'site_name', 'SiteName', 'nom_site', 'NomSite', 'sitename',
    ],
    'cell_name': [
        'cell_name', 'cell name', 'Cell Name', 'CELL NAME', 'CellName',
        'cellule', 'Cellule', 'cell', 'Cell', 'CELL',
    ],
    'bbu_name': [
        'bbu_name', 'bbu name', 'BBU Name', 'BBU NAME', 'BbuName', 'bbu', 'BBU',
    ],
    'enodeb_id': [
        'enodeb_id', 'enodeb id', 'eNodeB ID', 'ENODEB ID', 'EnodebId',
        'enodeb', 'eNodeB', 'ENODEB',
    ],
    'gnodeb_id': [
        'gnodeb_id', 'gnodeb id', 'gNodeB ID', 'GNODEB ID', 'GnodebId',
        'gnodeb', 'gNodeB', 'GNODEB',
    ],
    'log_serial_number': [
        'log_serial_number', 'log serial number', 'Log Serial Number',
        'LOG SERIAL NUMBER', 'LogSerialNumber', 'log_sn', 'LogSn',
    ],
    'dev_root_csn': [
        'dev_root_csn', 'dev root csn', 'Dev Root Csn', 'DEV ROOT CSN',
        'DevRootCsn',
    ],
    'user_label': [
        'user_label', 'user label', 'User Label', 'USER LABEL', 'UserLabel',
        'label', 'Label', 'LABEL',
    ],
    'equipment_alarm_serial_number': [
        'equipment_alarm_serial_number',
        'equipment alarm serial number', 'Equipment Alarm Serial Number',
        'EquipmentAlarmSerialNumber', 'equip_sn', 'EquipSn',
    ],
    'additional_information': [
        'additional_information', 'additional information',
        'Additional Information', 'ADDITIONAL INFORMATION',
        'AdditionalInformation', 'info_supplementaire', 'InfoSupplementaire',
        'additional_info', 'AdditionalInfo', 'info', 'Info', 'INFO',
    ],
    'maintenance_status': [
        'maintenance_status', 'maintenance status', 'Maintenance Status',
        'MAINTENANCE STATUS', 'MaintenanceStatus',
    ],
    'list_serial_number': [
        'list_serial_number', 'list serial number', 'List Serial Number',
        'LIST SERIAL NUMBER', 'ListSerialNumber', 'list_sn', 'ListSn',
    ],
    'trouble_ticket_id': [
        'trouble_ticket_id', 'trouble ticket id', 'Trouble Ticket ID',
        'TROUBLE TICKET ID', 'TroubleTicketId', 'ticket', 'Ticket', 'TICKET',
    ],
    'maintenance_region': [
        'maintenance_region', 'maintenance region', 'Maintenance Region',
        'MAINTENANCE REGION', 'MaintenanceRegion', 'region', 'Region', 'REGION',
    ],
    'subnet': [
        'subnet', 'Subnet', 'SUBNET', 'sous_reseau', 'SousReseau',
    ],
    'type': [
        'type', 'Type', 'TYPE', 'alarm_category', 'AlarmCategory',
        'categorie', 'Categorie', 'CATEGORIE',
    ],
    'request_id': [
        'request_id', 'request id', 'Request ID', 'REQUEST ID', 'RequestId',
    ],
    'common_alarm_identifier': [
        'common_alarm_identifier', 'common alarm identifier',
        'Common Alarm Identifier', 'COMMON ALARM IDENTIFIER',
        'CommonAlarmIdentifier',
    ],
    'toggling_times': [
        'toggling_times', 'toggling times', 'Toggling Times', 'TOGGLING TIMES',
        'TogglingTimes', 'toggles', 'Toggles',
    ],
    'external_resource_id': [
        'external_resource_id', 'external resource id',
        'External Resource ID', 'EXTERNAL RESOURCE ID', 'ExternalResourceId',
    ],
    'link_name': [
        'link_name', 'link name', 'Link Name', 'LINK NAME', 'LinkName',
        'lien', 'Lien', 'LIEN',
    ],
    'link_type': [
        'link_type', 'link type', 'Link Type', 'LINK TYPE', 'LinkType',
        'type_lien', 'TypeLien',
    ],
    'auto_clear': [
        'auto_clear', 'auto clear', 'Auto Clear', 'AUTO CLEAR', 'AutoClear',
        'auto_efface', 'AutoEfface',
    ],
    'clearance_type': [
        'clearance_type', 'clearance type', 'Clearance Type', 'CLEARANCE TYPE',
        'ClearanceType', 'type_effacement', 'TypeEffacement',
    ],
    'object_type': [
        'object_type', 'object type', 'Object Type', 'OBJECT TYPE', 'ObjectType',
        'type_objet', 'TypeObjet',
    ],
    'operation_impact_flag': [
        'operation_impact_flag', 'operation impact flag',
        'Operation Impact Flag', 'OPERATION IMPACT FLAG',
        'OperationImpactFlag', 'impact_operation', 'ImpactOperation',
    ],
    'received_on': [
        'received_on', 'received on', 'Received On', 'RECEIVED ON',
        'ReceivedOn', 'recu_le', 'RecuLe',
    ],
    'ne_address': [
        'ne_address', 'ne address', 'NE Address', 'NE ADDRESS', 'NeAddress',
        'adresse_ne', 'AdresseNe', 'ip_address', 'IpAddress',
    ],
    'alarm_duration': [
        'alarm_duration', 'alarm duration', 'Alarm Duration', 'ALARM DURATION',
        'AlarmDuration', 'duree', 'Duree', 'DUREE', 'duration', 'Duration',
    ],
    'associated_alarm_group_id': [
        'associated_alarm_group_id', 'associated alarm group id',
        'Associated Alarm Group ID', 'AssociatedAlarmGroupId',
    ],
    'ne_virtual_mark': [
        'ne_virtual_mark', 'ne virtual mark', 'NE Virtual Mark',
        'NE VIRTUAL MARK', 'NeVirtualMark',
    ],
    'occurrence_notify_time': [
        'occurrence_notify_time', 'occurrence notify time',
        'Occurrence Notify Time', 'OCCURRENCE NOTIFY TIME',
        'OccurrenceNotifyTime',
    ],
    'clearance_notify_time': [
        'clearance_notify_time', 'clearance notify time',
        'Clearance Notify Time', 'CLEARANCE NOTIFY TIME',
        'ClearanceNotifyTime',
    ],
}

DT_COLS = {
    'last_occurred', 'cleared_on', 'first_occurred', 'acknowledged_on',
    'received_on', 'occurrence_notify_time', 'clearance_notify_time',
}

MYSQL_COLS = [
    'alarm_type', 'severity', 'alarm_source', 'comment', 'name',
    'last_occurred', 'cleared_on', 'location_information', 'ne_type', 'mo_name',
    'occurrence_times', 'first_occurred', 'alarm_id', 'acknowledged_on',
    'cleared_by', 'acknowledged_by', 'clearance_status', 'acknowledgement_status',
    'source_system', 'rru_name', 'rf_site_name', 'cell_name', 'bbu_name',
    'enodeb_id', 'gnodeb_id', 'log_serial_number', 'dev_root_csn', 'user_label',
    'equipment_alarm_serial_number', 'additional_information', 'maintenance_status',
    'list_serial_number', 'trouble_ticket_id', 'maintenance_region', 'subnet', 'type',
    'request_id', 'common_alarm_identifier', 'toggling_times', 'external_resource_id',
    'link_name', 'link_type', 'auto_clear', 'clearance_type', 'object_type',
    'operation_impact_flag', 'received_on', 'ne_address', 'alarm_duration',
    'associated_alarm_group_id', 'ne_virtual_mark', 'occurrence_notify_time',
    'clearance_notify_time',
]

# ── Connexion MySQL ──────────────────────────────────────────


def get_db():
    return pymysql.connect(
        host=os.environ.get('DB_HOST',     'localhost'),
        port=int(os.environ.get('DB_PORT', 3306)),
        user=os.environ.get('DB_USER',     'root'),
        password=os.environ.get('DB_PASSWORD', ''),
        database=os.environ.get('DB_NAME',     'incidents_reseau'),
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def get_tables(domain):
    if not domain or domain == 'all':
        return ALL_TABLES
    t = DOMAIN_TABLE.get(domain)
    return [t] if t else ALL_TABLES


def status_where(status, prefix=''):
    col = f"{prefix}clearance_status" if prefix else "clearance_status"
    if status == 'cleared':
        return f" AND LOWER({col}) = 'cleared'"
    if status == 'uncleared':
        return f" AND LOWER({col}) != 'cleared'"
    return ''


def serialize(row):
    for k, v in row.items():
        if isinstance(v, datetime):
            row[k] = v.strftime('%Y-%m-%d %H:%M:%S')
    return row


def ensure_history_table(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS import_history (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            filename      VARCHAR(255),
            domain        VARCHAR(100),
            db_table      VARCHAR(100),
            rows_read     INT DEFAULT 0,
            rows_inserted INT DEFAULT 0,
            rows_error    INT DEFAULT 0,
            status        VARCHAR(50),
            import_date   DATETIME DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_domain (domain),
            INDEX idx_date   (import_date)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    # Ajoute import_date si la table existait sans cette colonne
    try:
        cur.execute(
            "ALTER TABLE import_history ADD COLUMN import_date DATETIME DEFAULT CURRENT_TIMESTAMP")
    except Exception:
        pass  # colonne déjà présente

# ══════════════════════════════════════════════════════════════
# /api/stats  — KPIs filtrés par domaine + statut
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/stats')
def api_stats():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')
    tables = get_tables(domain)
    sw = status_where(status)

    try:
        db = get_db()
        rows = []
        g_total = g_cl = g_un = 0
        with db.cursor() as cur:
            for table in tables:
                try:
                    cur.execute(f"SELECT COUNT(*) AS t FROM `{table}`")
                    total = cur.fetchone()['t']
                    cur.execute(
                        f"SELECT COUNT(*) AS c FROM `{table}` WHERE LOWER(clearance_status)='cleared'")
                    cl = cur.fetchone()['c']
                    un = total - cl
                    display = cl if status == 'cleared' else un if status == 'uncleared' else total
                    rows.append({
                        'domain':    TABLE_DOMAIN.get(table, table),
                        'table':     table,
                        'total':     total,
                        'cleared':   cl,
                        'uncleared': un,
                        'display':   display,
                        'rate':      round(cl / total * 100, 1) if total > 0 else 0,
                    })
                    g_total += total
                    g_cl += cl
                    g_un += un
                except pymysql.Error:
                    rows.append({'domain': TABLE_DOMAIN.get(table, table), 'table': table,
                                 'total': 0, 'cleared': 0, 'uncleared': 0, 'display': 0, 'rate': 0})
        db.close()
        return jsonify({
            'domains':   rows,
            'total':     g_total,
            'cleared':   g_cl,
            'uncleared': g_un,
            'rate':      round(g_cl / g_total * 100, 1) if g_total > 0 else 0,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/top10  — Top 10 alarmes filtrées
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/top10')
def api_top10():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')
    tables = get_tables(domain)
    sw = status_where(status)

    try:
        db = get_db()
        combined = {}
        with db.cursor() as cur:
            for table in tables:
                try:
                    cur.execute(f"""
                        SELECT `name` AS n, COUNT(*) AS cnt
                        FROM `{table}` WHERE 1=1 {sw}
                        GROUP BY `name` ORDER BY cnt DESC LIMIT 20
                    """)
                    for r in cur.fetchall():
                        k = r['n'] or 'Unknown'
                        combined[k] = combined.get(k, 0) + r['cnt']
                except pymysql.Error:
                    pass
        db.close()
        top = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:10]
        return jsonify([{'name': n, 'count': c} for n, c in top])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/bagots  — Top 10 sites avec occurrence_times > 1
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/bagots')
def api_bagots():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')
    tables = get_tables(domain)
    sw = status_where(status)

    try:
        db = get_db()
        combined = {}
        with db.cursor() as cur:
            for table in tables:
                try:
                    cur.execute(f"""
                        SELECT
                            COALESCE(NULLIF(rf_site_name,''), NULLIF(alarm_source,''),
                                     NULLIF(bbu_name,''), 'Unknown') AS site,
                            SUM(
                                CASE
                                    WHEN occurrence_times REGEXP '^[0-9]+$'
                                    THEN CAST(occurrence_times AS UNSIGNED)
                                    ELSE 1
                                END
                            ) AS total_occ
                        FROM `{table}`
                        WHERE 1=1 {sw}
                        GROUP BY site
                        HAVING total_occ > 1
                        ORDER BY total_occ DESC
                        LIMIT 20
                    """)
                    for r in cur.fetchall():
                        s = r['site'] or 'Unknown'
                        combined[s] = combined.get(s, 0) + int(r['total_occ'])
                except pymysql.Error:
                    pass
        db.close()
        top = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:10]
        return jsonify([{'site': s, 'count': c} for s, c in top])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/weekly  — Bilan hebdomadaire filtré
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/weekly')
def api_weekly():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')
    tables = get_tables(domain)
    today = datetime.now()

    try:
        db = get_db()
        weeks = []
        with db.cursor() as cur:
            for i in range(7, -1, -1):
                w0 = today - timedelta(weeks=i+1)
                w1 = today - timedelta(weeks=i)
                label = f"S-{i}" if i > 0 else "Cette sem."
                cl = un = 0
                for table in tables:
                    try:
                        cur.execute(f"""
                            SELECT
                                SUM(CASE WHEN LOWER(clearance_status)='cleared'  THEN 1 ELSE 0 END) AS cl,
                                SUM(CASE WHEN LOWER(clearance_status)!='cleared' THEN 1 ELSE 0 END) AS un
                            FROM `{table}`
                            WHERE first_occurred BETWEEN %s AND %s
                        """, (w0, w1))
                        r = cur.fetchone()
                        cl += r['cl'] or 0
                        un += r['un'] or 0
                    except pymysql.Error:
                        try:
                            cur.execute(
                                f"SELECT COUNT(*) AS c FROM `{table}` WHERE LOWER(clearance_status)='cleared'")
                            cl += (cur.fetchone()['c'] or 0) // 8
                            cur.execute(
                                f"SELECT COUNT(*) AS c FROM `{table}` WHERE LOWER(clearance_status)!='cleared'")
                            un += (cur.fetchone()['c'] or 0) // 8
                        except:
                            pass

                # Applique le filtre statut
                if status == 'cleared':
                    weeks.append(
                        {'week': label, 'cleared': cl, 'uncleared': 0})
                elif status == 'uncleared':
                    weeks.append(
                        {'week': label, 'cleared': 0, 'uncleared': un})
                else:
                    weeks.append(
                        {'week': label, 'cleared': cl, 'uncleared': un})
        db.close()
        return jsonify(weeks)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/severity  — Sévérité filtrée
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/severity')
def api_severity():
    domain = request.args.get('domain', 'all')
    status = request.args.get('status', 'all')
    tables = get_tables(domain)
    sw = status_where(status)

    try:
        db = get_db()
        result = []
        with db.cursor() as cur:
            for table in tables:
                dom = TABLE_DOMAIN.get(table, table)
                try:
                    cur.execute(f"""
                        SELECT
                            SUM(CASE WHEN LOWER(severity) IN ('critical','critique')             THEN 1 ELSE 0 END) AS critical,
                            SUM(CASE WHEN LOWER(severity) IN ('major','majeur')                  THEN 1 ELSE 0 END) AS major,
                            SUM(CASE WHEN LOWER(severity) IN ('minor','mineur')                  THEN 1 ELSE 0 END) AS minor,
                            SUM(CASE WHEN LOWER(severity) IN ('warning','avertissement','warn')  THEN 1 ELSE 0 END) AS warning
                        FROM `{table}` WHERE 1=1 {sw}
                    """)
                    r = cur.fetchone()
                    result.append({
                        'domain':   dom,
                        'critical': r['critical'] or 0,
                        'major':    r['major'] or 0,
                        'minor':    r['minor'] or 0,
                        'warning':  r['warning'] or 0,
                    })
                except pymysql.Error:
                    result.append({'domain': dom, 'critical': 0,
                                  'major': 0, 'minor': 0, 'warning': 0})
        db.close()
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/history  — Historique imports
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/history')
def api_history():
    domain = request.args.get('domain', 'all')
    try:
        db = get_db()
        with db.cursor() as cur:
            if domain == 'all':
                cur.execute("""
                    SELECT * FROM import_history
                    ORDER BY imported_at DESC LIMIT 100
                """)
            else:
                cur.execute("""
                    SELECT * FROM import_history
                    WHERE domain = %s
                    ORDER BY imported_at DESC LIMIT 100
                """, (domain,))
            rows = [serialize(r) for r in cur.fetchall()]
        db.close()
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@stats_bp.route('/history/<int:eid>', methods=['DELETE'])
def api_delete_history(eid):
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute("DELETE FROM import_history WHERE id = %s", (eid,))
        db.close()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/import  — Import manuel XLSX/CSV
# Accepte TOUTES les variantes de noms de colonnes Excel
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/import', methods=['POST'])
def api_import():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier reçu'}), 400

    file = request.files['file']
    domain = request.form.get('domain', 'VSWR')
    table = DOMAIN_TABLE.get(domain)
    filename = file.filename

    if not table:
        return jsonify({'error': f'Domaine inconnu : {domain}'}), 400

    # Sauvegarde data/raw/
    try:
        raw_dir = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))),
            'data', 'raw'
        )
        os.makedirs(raw_dir, exist_ok=True)
        file.seek(0)
        file.save(os.path.join(raw_dir, filename))
        file.seek(0)
    except Exception:
        pass

    try:
        content = file.read()
        df = (pd.read_csv(BytesIO(content), encoding='utf-8', errors='replace')
              if filename.lower().endswith('.csv')
              else pd.read_excel(BytesIO(content)))

        # Normalise les en-têtes : strip whitespace seulement (garde la casse pour le mapping)
        df.columns = [str(c).strip() for c in df.columns]
        rows_read = len(df)

        # Construit un index de lookup rapide : nom_colonne_normalisé → nom_réel_dans_df
        df_cols_lower = {c.lower().replace(' ', '_'): c for c in df.columns}
        df_cols_exact = {c: c for c in df.columns}

        def find_col(mysql_col):
            """Trouve la colonne Excel correspondant à mysql_col"""
            # 1. Cherche exact (tel quel)
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                if candidate in df_cols_exact:
                    return candidate
            # 2. Cherche normalisé (lowercase + underscores)
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                norm = candidate.lower().replace(' ', '_')
                if norm in df_cols_lower:
                    return df_cols_lower[norm]
            return None

        def get_val(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            v = row.get(col)
            s = str(v).strip() if v is not None else ''
            return s if s not in ('nan', 'None', 'NaT', 'NaN', '') else None

        def parse_dt(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            try:
                return pd.to_datetime(row[col]).strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                return None

        placeholders = ', '.join(['%s'] * len(MYSQL_COLS))
        col_list = ', '.join([f'`{c}`' for c in MYSQL_COLS])
        sql = f"INSERT INTO `{table}` ({col_list}) VALUES ({placeholders})"

        rows_inserted = rows_error = 0
        import_status = 'ok'

        db = get_db()
        with db.cursor() as cur:
            ensure_history_table(cur)
            for _, row in df.iterrows():
                try:
                    values = [
                        parse_dt(row, c) if c in DT_COLS else get_val(row, c)
                        for c in MYSQL_COLS
                    ]
                    cur.execute(sql, values)
                    rows_inserted += 1
                except Exception:
                    rows_error += 1

            if rows_inserted == 0 and rows_error > 0:
                import_status = 'error'
            elif rows_error > 0:
                import_status = 'partial'

            cur.execute("""
                INSERT INTO import_history
                    (file_name, domain, db_table, rows_read, rows_inserted, status, imported_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (filename, domain, table, rows_read, rows_inserted, import_status, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        db.close()

        # Sauvegarde CSV processed
        try:
            proc_dir = os.path.join(
                os.path.dirname(os.path.dirname(
                    os.path.dirname(os.path.abspath(__file__)))),
                'data', 'processed'
            )
            os.makedirs(proc_dir, exist_ok=True)
            df.to_csv(os.path.join(
                proc_dir, f"{table}_clean.csv"), index=False, encoding='utf-8')
        except Exception:
            pass

        res = {
            'status':        import_status,
            'filename':      filename,
            'domain':        domain,
            'table':         table,
            'rows_read':     rows_read,
            'rows_inserted': rows_inserted,
            'rows_error':    rows_error,
            'message':       f'{rows_inserted} lignes insérées dans `{table}` · {rows_error} erreurs',
        }
        print(f"<<< 200 OK (Import): {rows_inserted} rows inserted into {table}")
        return jsonify(res)
    except Exception as e:
        return jsonify({'error': str(e), 'status': 'error'}), 500

# ══════════════════════════════════════════════════════════════
# /api/import-auto  — Import avec classification IA
# ══════════════════════════════════════════════════════════════


CLASSIFICATION_RULES = {
    'VSWR': [
        'vswr', 'voltage standing wave', 'standing wave', 'rf unit vswr',
        'antenna vswr', 'vswr alarm', 'vswr threshold', 'vswr high', 'vswr critical',
        'rf cable', 'rf port', 'tx vswr', 'rru vswr', 'antenna port vswr',
        'vswr module', 'vswr degraded', 'cable vswr', 'vswr warning', 'rf vswr',
    ],
    'Clock': [
        'clock', 'sync', 'synchroni', 'timing', 'reference clock', 'clock reference',
        'clock source', 'ptp', 'gps clock', 'ntp', 'clock lost', 'clock fail',
        'stratum', 'pll', 'clock link', 'ip clock', 'gnss clock', 'external clock',
        'clock holdover', 'clock quality', 'clock output', 'clock problem',
        'time sync', 'frequency sync', 'sync signal',
    ],
    'RTWP': [
        'rtwp', 'wideband power', 'uplink interference', 'noise floor', 'rtwp high',
        'rtwp threshold', 'cell rtwp', 'received total', 'uplink quality',
        'rtwp excessive', 'interference detected', 'high interference',
        'interference source', 'rtwp degraded', 'rtwp warning', 'rtwp level',
        'uplink noise', 'ul interference', 'rx interference',
    ],
    'ENV': [
        'mains', 'power supply', 'battery', 'temperature', 'fan', 'flooding',
        'smoke', 'humidity', 'door', 'access', 'environ', 'ac fault', 'cooling',
        'air condition', 'generator', 'ups', 'rectifier', 'energy', 'cabinet',
        'shelter', 'input out of range', 'voltage low', 'voltage high', 'thermal',
        'heat', 'fire', 'intrusion', 'power failure', 'power loss', 'dc supply',
        'ac supply', 'electrical', 'diesel',
    ],
    'Impact Service': [
        'impact', 'cell out', 'oss', 'disconnected', 'unreachable', 'call drop',
        'throughput', 'handover', 'ne disconnected', 'ne unreachable',
        'traffic impact', 'service degraded', 'cell unavailable', 'lte cell',
        'sctp', 'x2 interface', 'ald', 'pci conflict', 'certificate', 'ip pm',
        'local cell unusable', 'cell traffic unavailable', 'link failure',
        'ne disconnected from oss', 'service impact', 'out of service',
        'radio link', 'cell blocked',
    ],
}

DOMAIN_TABLE_FULL = {**DOMAIN_TABLE, 'Autres': 'autres_alarmes'}


def classify_local(name, alarm_type):
    text = f"{name or ''} {alarm_type or ''}".lower()
    scores = {d: 0 for d in CLASSIFICATION_RULES}
    for domain, kws in CLASSIFICATION_RULES.items():
        for kw in kws:
            if kw in text:
                scores[domain] += 2 if (kw in (name or '').lower()
                                        and kw in (alarm_type or '').lower()) else 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def classify_ai(name, alarm_type, api_key):
    import urllib.request
    prompt = (
        "Expert réseau RAN. Classifie cette alarme dans un de ces domaines :\n"
        "VSWR, Clock, RTWP, ENV, Impact Service, Autres\n\n"
        f"name: \"{name}\"\nalarm_type: \"{alarm_type}\"\n\n"
        "Réponds UNIQUEMENT avec un mot parmi : VSWR, Clock, RTWP, ENV, Impact Service, Autres"
    )
    body = json.dumps({
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 10,
        "messages": [{"role": "user", "content": prompt}]
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"Content-Type": "application/json",
                 "x-api-key": api_key,
                 "anthropic-version": "2023-06-01"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            txt = json.loads(resp.read())["content"][0]["text"].strip()
            for d in list(CLASSIFICATION_RULES.keys()) + ["Autres"]:
                if d.lower() in txt.lower():
                    return d
    except Exception:
        pass
    return "Autres"


@stats_bp.route('/import-auto', methods=['POST'])
def api_import_auto():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier reçu'}), 400

    file = request.files['file']
    api_key = request.form.get('api_key', '').strip()
    filename = file.filename

    try:
        raw_dir = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))),
            'data', 'raw'
        )
        os.makedirs(raw_dir, exist_ok=True)
        file.seek(0)
        file.save(os.path.join(raw_dir, filename))
        file.seek(0)
    except Exception:
        pass

    try:
        content = file.read()
        df = (pd.read_csv(BytesIO(content), encoding='utf-8', errors='replace')
              if filename.lower().endswith('.csv')
              else pd.read_excel(BytesIO(content)))

        df.columns = [str(c).strip() for c in df.columns]
        df_cols_lower = {c.lower().replace(' ', '_'): c for c in df.columns}
        df_cols_exact = {c: c for c in df.columns}
        rows_total = len(df)

        def find_col(mysql_col):
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                if candidate in df_cols_exact:
                    return candidate
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                norm = candidate.lower().replace(' ', '_')
                if norm in df_cols_lower:
                    return df_cols_lower[norm]
            return None

        def get_val(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            v = row.get(col)
            s = str(v).strip() if v is not None else ''
            return s if s not in ('nan', 'None', 'NaT', 'NaN', '') else None

        def parse_dt(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            try:
                return pd.to_datetime(row[col]).strftime('%Y-%m-%d %H:%M:%S')
            except:
                return None

        placeholders = ', '.join(['%s'] * len(MYSQL_COLS))
        col_list = ', '.join([f'`{c}`' for c in MYSQL_COLS])

        counts = {d: 0 for d in list(DOMAIN_TABLE.keys()) + ['Autres']}
        errors = {d: 0 for d in list(DOMAIN_TABLE.keys()) + ['Autres']}

        db = get_db()
        with db.cursor() as cur:
            ensure_history_table(cur)

            for _, row in df.iterrows():
                name = get_val(row, 'name') or ''
                alarm_type = get_val(row, 'alarm_type') or ''

                domain = classify_local(name, alarm_type)
                if domain is None and api_key:
                    domain = classify_ai(name, alarm_type, api_key)
                if domain is None:
                    domain = 'Autres'

                table = DOMAIN_TABLE_FULL.get(domain, 'autres_alarmes')
                sql = f"INSERT INTO `{table}` ({col_list}) VALUES ({placeholders})"
                try:
                    values = [parse_dt(row, c) if c in DT_COLS else get_val(
                        row, c) for c in MYSQL_COLS]
                    cur.execute(sql, values)
                    counts[domain] += 1
                except Exception:
                    errors[domain] += 1

            # Log une entrée par domaine utilisé
            for domain, cnt in counts.items():
                if cnt > 0 or errors[domain] > 0:
                    t = DOMAIN_TABLE_FULL.get(domain, 'autres_alarmes')
                    st = 'ok' if errors[domain] == 0 else (
                        'partial' if cnt > 0 else 'error')
                    cur.execute("""
                        INSERT INTO import_history
                            (file_name, domain, db_table, rows_read, rows_inserted, status, imported_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                    """, (filename, domain, t, cnt + errors[domain], cnt, st, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        db.close()
        total_ins = sum(counts.values())
        total_err = sum(errors.values())

        return jsonify({
            'status':        'ok',
            'filename':      filename,
            'rows_total':    rows_total,
            'rows_inserted': total_ins,
            'rows_error':    total_err,
            'unclassified':  counts.get('Autres', 0),
            'method':        'Claude AI' if api_key else 'Mots-clés',
            'by_domain': [
                {'domain': d, 'table': DOMAIN_TABLE_FULL.get(d, 'autres_alarmes'),
                 'inserted': counts[d], 'errors': errors[d]}
                for d in list(DOMAIN_TABLE.keys()) + ['Autres']
                if counts[d] > 0 or errors[d] > 0
            ],
            'message': f"{total_ins} alarmes insérées · {counts.get('Autres', 0)} dans Autres",
        })
    except Exception as e:
        return jsonify({'error': str(e), 'status': 'error'}), 500

# ══════════════════════════════════════════════════════════════
# /api/clear  — Vider une ou toutes les tables
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/clear', methods=['POST'])
def api_clear():
    # Load JSON safely
    try:
        data = request.get_json(silent=True) or {}
    except:
        data = {}
        
    domain = data.get('domain', 'all')
    print(f">>> POST /api/clear (domain={domain})")
    
    try:
        db = get_db()
        with db.cursor() as cur:
            if domain == 'all':
                for t in ALL_TABLES:
                    try:
                        print(f"  Truncating table `{t}`")
                        cur.execute(f"TRUNCATE TABLE `{t}`")
                    except Exception as te:
                        print(f"  Error truncating `{t}`: {te}")
                
                try:
                    cur.execute("TRUNCATE TABLE import_history")
                except:
                    pass
                msg = 'Toutes les tables vidées'
            else:
                t = DOMAIN_TABLE.get(domain)
                if not t:
                    return jsonify({'error': f'Domaine inconnu : {domain}'}), 400
                
                print(f"  Truncating table `{t}` (domain={domain})")
                cur.execute(f"TRUNCATE TABLE `{t}`")
                cur.execute("DELETE FROM import_history WHERE domain = %s", (domain,))
                msg = f'Table `{t}` vidée'
                
        db.close()
        print(f"<<< 200 OK (Clear): {msg}")
        return jsonify({'status': 'ok', 'message': msg})
    except Exception as e:
        print(f"<<< 500 ERROR (Clear): {str(e)}")
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/sites  — Liste des sites affectés par domaine
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/sites')
def api_sites():
    domain = request.args.get('domain', 'VSWR')
    status = request.args.get('status', 'all')
    table = DOMAIN_TABLE.get(domain)
    if not table:
        return jsonify({'error': 'Domaine inconnu'}), 400
    sw = status_where(status)
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute(f"""
                SELECT
                    COALESCE(NULLIF(rf_site_name,''), NULLIF(alarm_source,''),
                             NULLIF(bbu_name,''), 'Unknown') AS site,
                    COUNT(*) AS total,
                    SUM(CASE WHEN LOWER(clearance_status)='cleared'  THEN 1 ELSE 0 END) AS cleared,
                    SUM(CASE WHEN LOWER(clearance_status)!='cleared' THEN 1 ELSE 0 END) AS uncleared,
                    MAX(first_occurred) AS last_seen
                FROM `{table}` WHERE 1=1 {sw}
                GROUP BY site
                ORDER BY total DESC
            """)
            rows = []
            for r in cur.fetchall():
                r = serialize(r)
                r['rate'] = round(r['cleared']/r['total']*100,
                                  1) if r['total'] > 0 else 0
                rows.append(r)
        db.close()
        return jsonify({'sites': rows, 'domain': domain, 'table': table})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/site-alarms  — Toutes les alarmes d'un site précis
# ══════════════════════════════════════════════════════════════


@stats_bp.route('/site-alarms')
def api_site_alarms():
    domain = request.args.get('domain', 'VSWR')
    site = request.args.get('site', '')
    status = request.args.get('status', 'all')
    table = DOMAIN_TABLE.get(domain)
    if not table:
        return jsonify({'error': 'Domaine inconnu'}), 400
    if not site:
        return jsonify({'error': 'Paramètre site manquant'}), 400
    sw = status_where(status)
    try:
        db = get_db()
        with db.cursor() as cur:
            cur.execute(f"""
                SELECT id, name, alarm_type, severity, clearance_status,
                       first_occurred, last_occurred, cleared_on,
                       alarm_source, rf_site_name, bbu_name, cell_name,
                       occurrence_times, additional_information, location_information
                FROM `{table}`
                WHERE (rf_site_name=%s OR alarm_source=%s OR bbu_name=%s)
                  AND 1=1 {sw}
                ORDER BY first_occurred DESC
                LIMIT 500
            """, (site, site, site))
            rows = [serialize(r) for r in cur.fetchall()]
        db.close()
        return jsonify({'alarms': rows, 'site': site, 'domain': domain, 'count': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ══════════════════════════════════════════════════════════════
# /api/sites  — Liste des sites affectés pour un domaine
# ══════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════
# IMPORT INTELLIGENT — Modèle ML local (TF-IDF + Random Forest)
# ══════════════════════════════════════════════════════════════
_sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'ml'))


def _get_predictor():
    try:
        import predictor
        return predictor
    except ImportError:
        return None


@stats_bp.route('/import-ml', methods=['POST'])
def api_import_ml():
    """Import avec classification par modèle ML local"""
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier reçu'}), 400

    file = request.files['file']
    filename = file.filename
    predictor = _get_predictor()

    # Vérifie si le modèle est disponible
    if predictor is None or not predictor.model_available():
        return jsonify({
            'error': 'Modèle ML non trouvé',
            'detail': 'Exécutez d\'abord : python ml/model_train.py',
            'model_missing': True
        }), 400

    # Sauvegarde raw
    try:
        raw_dir = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))),
            'data', 'raw'
        )
        os.makedirs(raw_dir, exist_ok=True)
        file.seek(0)
        file.save(os.path.join(raw_dir, filename))
        file.seek(0)
    except Exception:
        pass

    try:
        content = file.read()
        df = (pd.read_csv(BytesIO(content), encoding='utf-8', errors='replace')
              if filename.lower().endswith('.csv')
              else pd.read_excel(BytesIO(content)))

        df.columns = [str(c).strip() for c in df.columns]
        df_cols_lower = {c.lower().replace(' ', '_'): c for c in df.columns}
        df_cols_exact = {c: c for c in df.columns}
        rows_total = len(df)

        def find_col(mysql_col):
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                if candidate in df_cols_exact:
                    return candidate
            for candidate in COL_MAP.get(mysql_col, [mysql_col]):
                norm = candidate.lower().replace(' ', '_')
                if norm in df_cols_lower:
                    return df_cols_lower[norm]
            return None

        def get_val(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            v = row.get(col)
            s = str(v).strip() if v is not None else ''
            return s if s not in ('nan', 'None', 'NaT', 'NaN', '') else None

        def parse_dt(row, mysql_col):
            col = find_col(mysql_col)
            if col is None:
                return None
            try:
                return pd.to_datetime(row[col]).strftime('%Y-%m-%d %H:%M:%S')
            except:
                return None

        placeholders = ', '.join(['%s'] * len(MYSQL_COLS))
        col_list = ', '.join([f'`{c}`' for c in MYSQL_COLS])

        counts = {d: 0 for d in list(DOMAIN_TABLE.keys()) + ['Autres']}
        errors = {d: 0 for d in list(DOMAIN_TABLE.keys()) + ['Autres']}
        details = []  # pour retourner les résultats ligne par ligne

        db = get_db()
        with db.cursor() as cur:
            ensure_history_table(cur)

            for _, row in df.iterrows():
                name = get_val(row, 'name') or ''
                alarm_type = get_val(row, 'alarm_type') or ''

                # Classification ML
                domain, confidence = predictor.predict(name, alarm_type)

                # Si confiance trop faible → Autres
                if domain is None or confidence < 0.30:
                    domain = 'Autres'
                    confidence = 0.0

                DOMAIN_TABLE_FULL = {**DOMAIN_TABLE,
                                     'Autres': 'autres_alarmes'}
                table = DOMAIN_TABLE_FULL.get(domain, 'autres_alarmes')
                sql = f"INSERT INTO `{table}` ({col_list}) VALUES ({placeholders})"

                try:
                    values = [parse_dt(row, c) if c in DT_COLS else get_val(
                        row, c) for c in MYSQL_COLS]
                    cur.execute(sql, values)
                    counts[domain] += 1
                    details.append(
                        {'name': name, 'domain': domain, 'confidence': round(confidence, 2)})
                except Exception:
                    errors[domain] += 1

            # Log historique par domaine
            for domain, cnt in counts.items():
                if cnt > 0 or errors[domain] > 0:
                    t = {
                        **DOMAIN_TABLE, 'Autres': 'autres_alarmes'}.get(domain, 'autres_alarmes')
                    st = 'ok' if errors[domain] == 0 else (
                        'partial' if cnt > 0 else 'error')
                    cur.execute("""
                        INSERT INTO import_history
                            (file_name, domain, db_table, rows_read, rows_inserted, status, imported_at)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                    """, (filename, domain, t, cnt + errors[domain], cnt, st, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        db.close()

        total_ins = sum(counts.values())
        avg_conf = round(sum(d['confidence'] for d in details) /
                         len(details) * 100, 1) if details else 0

        return jsonify({
            'status':          'ok',
            'filename':        filename,
            'rows_total':      rows_total,
            'rows_inserted':   total_ins,
            'rows_error':      sum(errors.values()),
            'avg_confidence':  avg_conf,
            'method':          'Modèle ML (TF-IDF + Random Forest)',
            'by_domain': [
                {'domain': d, 'table': {**DOMAIN_TABLE, 'Autres': 'autres_alarmes'}.get(d, 'autres_alarmes'),
                 'inserted': counts[d], 'errors': errors[d]}
                for d in list(DOMAIN_TABLE.keys()) + ['Autres']
                if counts[d] > 0 or errors[d] > 0
            ],
            'message': f"{total_ins} alarmes classifiées · confiance moy. {avg_conf}%",
        })
    except Exception as e:
        return jsonify({'error': str(e), 'status': 'error'}), 500


@stats_bp.route('/ml-status')
def api_ml_status():
    """Vérifie si le modèle ML est disponible"""
    predictor = _get_predictor()
    available = predictor is not None and predictor.model_available()
    ml_dir = os.path.join(
        os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))), 'ml'
    )
    csv_path = os.path.join(ml_dir, 'training_data.csv')
    user_examples = 0
    if os.path.exists(csv_path):
        try:
            import csv
            with open(csv_path, encoding='utf-8') as f:
                user_examples = sum(1 for _ in csv.reader(f)) - 1
        except:
            pass
    return jsonify({
        'available':     available,
        'model_path':    os.path.join(ml_dir, 'alarm_classifier.pkl'),
        'user_examples': max(0, user_examples),
    })


@stats_bp.route('/ml-train', methods=['POST'])
def api_ml_train():
    """Lance l'entraînement du modèle (bloquant ~5 secondes)"""
    try:
        ml_dir = os.path.join(
            os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.abspath(__file__)))), 'ml'
        )
        train_script = os.path.join(ml_dir, 'model_train.py')
        import subprocess
        result = subprocess.run(
            [_sys.executable, train_script],
            capture_output=True, text=True, timeout=120
        )
        predictor = _get_predictor()
        if predictor:
            predictor.reload_model()
        return jsonify({
            'status': 'ok' if result.returncode == 0 else 'error',
            'output': result.stdout[-2000:] if result.stdout else '',
            'error':  result.stderr[-500:] if result.stderr else '',
            'message': 'Modèle entraîné avec succès' if result.returncode == 0 else 'Erreur lors de l\'entraînement',
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@stats_bp.route('/ml-feedback', methods=['POST'])
def api_ml_feedback():
    """Enregistre une correction de classification (pour ré-entraînement)"""
    data = request.get_json() or {}
    name = data.get('name', '').strip()
    alarm_type = data.get('alarm_type', '').strip()
    domain = data.get('domain', '').strip()
    if not name or not domain:
        return jsonify({'error': 'name et domain requis'}), 400
    try:
        predictor = _get_predictor()
        if predictor:
            predictor.add_training_example(name, alarm_type, domain)
        return jsonify({'status': 'ok', 'message': f'Exemple ajouté : {name} → {domain}'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
