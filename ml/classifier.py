"""
DRS 003 — Classificateur d'alarmes par domaine
Place ce fichier dans : ml/classifier.py
"""

import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ── Base de connaissances ──────────────────────────────────────
DOMAIN_KNOWLEDGE = {
    "VSWR": {
        "names": [
            "RF Unit VSWR Threshold Crossed",
            "CDU VSWR Critical",
            "VSWR Alarm",
            "Antenna VSWR",
            "RF VSWR",
        ],
        "keywords": [
            "vswr", "voltage standing wave", "antenna", "rf unit",
            "threshold crossed", "cdu vswr", "rf vswr", "standing wave ratio"
        ],
        "types": ["Hardware system"],
    },
    "Clock": {
        "names": [
            "Board Clock Input Unavailable",
            "GNSS Locked Satellites Insufficient",
            "GNSS Clock Output Unavailable",
            "System Clock Unlocked",
            "RF Unit Clock Problem",
            "External Clock Reference Problem",
            "IP Clock Link Failure",
            "GNSS Antenna Fault",
        ],
        "keywords": [
            "clock", "gnss", "sync", "synchronization", "timing",
            "reference", "locked", "satellite", "ptp", "ieee 1588",
            "clock input", "clock output", "clock unlocked", "clock problem",
            "ip clock", "board clock", "external clock"
        ],
        "types": ["Power system", "Hardware system", "Running system"],
    },
    "RTWP": {
        "names": [
            "Cell RTWP Excessive",
            "RF Unit RX Channel RTWP/RSSI Unbalanced",
            "RF Unit RX Channel RTWP/RSSI Too Low",
            "Cell RTWP Excessive Interference",
        ],
        "keywords": [
            "rtwp", "rssi", "interference", "rx channel", "cell rtwp",
            "excessive", "unbalanced", "too low", "radio interference",
            "received total wideband power", "uplink interference"
        ],
        "types": ["QoS", "Hardware system"],
    },
    "ENV": {
        "names": [
            "Mains Input Out of Range",
            "Battery Power Unavailable",
            "Battery Not In Position",
            "AC Surge Protector Fault",
            "BBU DC Output Out of Range",
            "Battery Current Out of Range",
            "Battery Temperature Unacceptable",
            "Abnormal Cabinet Input Voltage",
            "Power Module Abnormal",
            "Cooler Fault",
            "Burglar Alarm",
            "Extend Alarm",
            "Board Temperature Unacceptable",
            "RF Unit DC Input Power Failure",
            "Load Disconnect",
            "Power Supply DC Output Out of Range",
            "PDF Branch Output Switch Off",
            "PMU Internal Interface Communication Failure",
            "Power Module and Monitoring Module Communication Failure",
            "RF Unit External Power Supply Insufficient",
            "RF Unit ALD Current Out of Range",
            "RET Antenna Motor Fault",
            "Switch Device Link Status Fault",
            "Switch Device Interface Error Fault",
            "DEFAUT CLIM",
            "ALARME GENERALE GROUPE ELECTROGENE",
            "GROUPE ELECTROGENE EN MARCHE",
            "Ge en Marche",
            "Ge Non Automatique",
            "Defaut General GE",
            "Defaut ATS",
            "Energie Non Urgente",
            "Alarme Energie Non Urgente",
            "Ouverture Porte",
            "Onduleur",
            "DEFAUT CLIM 3 MSC",
            "Genset HVAC en Marche",
            "Defaut General Genset HVAC",
            "Defaut ATS HVAC 1",
            "Defaut ATS HVAC 2",
            "GROUPE ELECTROGENE NON AUTOMATIQUE",
            "Defaut_Mineur_UPS_2",
            "Phase L3 Under Voltage",
        ],
        "keywords": [
            "environment", "power", "battery", "temperature", "cooling",
            "mains", "dc", "ac", "voltage", "current", "generator",
            "electrogene", "clim", "climatisation", "porte", "door",
            "onduleur", "ups", "surge", "protector", "cabinet",
            "bbu dc", "pdf branch", "pmu", "hvac", "genset",
            "ats", "energie", "alarme generale", "defaut clim",
            "burglar", "extend alarm", "board temperature",
            "power module", "load disconnect", "ret antenna"
        ],
        "types": ["Environment system", "Power system"],
    },
    "Impact Service": {
        "names": [
            "NE Is Disconnected",
            "OML Fault",
            "NE Disconnected from OSS",
            "Network Element Disconnected",
        ],
        "keywords": [
            "ne is disconnected", "oml fault", "disconnected", "oss",
            "network element", "supervision", "management", "unreachable",
            "connectivity lost", "ne disconnect", "oml", "sctp",
            "link fault", "ip connectivity", "communication failure"
        ],
        "types": ["Communication system", "Internal"],
    },
}

# ── Construction du corpus TF-IDF ─────────────────────────────


def build_corpus():
    corpus = []
    labels = []
    for domain, data in DOMAIN_KNOWLEDGE.items():
        for name in data["names"]:
            text = name + " " + name + " " + " ".join(data["keywords"])
            corpus.append(text.lower())
            labels.append(domain)
        for kw in data["keywords"]:
            corpus.append(kw.lower())
            labels.append(domain)
    return corpus, labels


def normalize(text):
    if not text:
        return ""
    text = str(text).lower().strip()
    text = re.sub(r'[^a-z0-9\s/]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text

# ── Classificateur ─────────────────────────────────────────────


class AlarmClassifier:

    def __init__(self):
        self.corpus, self.labels = build_corpus()
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 3), max_features=8000)
        self.matrix = self.vectorizer.fit_transform(self.corpus)

    def classify(self, name, alarm_type=None, additional_info=None):
        name = str(name) if name else ""
        alarm_type = str(alarm_type) if alarm_type else ""
        additional_info = str(additional_info) if additional_info else ""

        name_norm = normalize(name)

        # Etape 1 : correspondance exacte
        for domain, data in DOMAIN_KNOWLEDGE.items():
            for ref_name in data["names"]:
                if normalize(ref_name) == name_norm:
                    return domain, 100.0, "exact_match"

        # Etape 2 : correspondance partielle
        for domain, data in DOMAIN_KNOWLEDGE.items():
            for ref_name in data["names"]:
                ref_norm = normalize(ref_name)
                if ref_norm in name_norm or name_norm in ref_norm:
                    return domain, 95.0, "partial_match"

        # Etape 3 : mots-cles metier
        text_combined = name_norm + " " + normalize(alarm_type)
        scores = {}
        for domain, data in DOMAIN_KNOWLEDGE.items():
            score = 0
            for kw in data["keywords"]:
                if normalize(kw) in text_combined:
                    score += 2 if len(kw.split()) > 1 else 1
            scores[domain] = score

        best_domain = max(scores, key=scores.get)
        best_score = scores[best_domain]
        if best_score >= 2:
            total = sum(scores.values()) or 1
            confidence = min(90.0, (best_score / total) * 100 + 40)
            return best_domain, round(confidence, 1), "keywords"

        # Etape 4 : TF-IDF similarity
        query = name_norm + " " + \
            normalize(alarm_type) + " " + normalize(additional_info)
        if not query.strip():
            return "ENV", 10.0, "default"

        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.matrix).flatten()
        best_idx = np.argmax(sims)
        best_sim = sims[best_idx]

        if best_sim > 0.05:
            domain = self.labels[best_idx]
            confidence = round(float(best_sim) * 100, 1)
            method = "tfidf_high" if best_sim > 0.3 else "tfidf_nearest"
            return domain, confidence, method

        # Etape 5 : domaine le plus proche
        domain_scores = {d: 0.0 for d in DOMAIN_KNOWLEDGE}
        for i, sim in enumerate(sims):
            domain_scores[self.labels[i]] = max(
                domain_scores[self.labels[i]], sim)

        best_domain = max(domain_scores, key=domain_scores.get)
        return best_domain, round(domain_scores[best_domain] * 100, 1), "nearest_concept"


# ── Enrichissement depuis fichier de reference ─────────────────
def enrich_from_file(filepath, domain):
    import openpyxl

    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    ws = wb.active

    headers = None
    header_row = 6

    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=10, values_only=True)):
        if row[1] == 'Severity':
            headers = list(row)
            header_row = i + 1
            break

    if not headers:
        wb.close()
        return 0

    headers_norm = [str(h).strip() if h else '' for h in headers]
    name_col = next((i for i, h in enumerate(
        headers_norm) if h == 'Name'), None)

    if name_col is None:
        wb.close()
        return 0

    new_names = set(DOMAIN_KNOWLEDGE[domain]["names"])
    count = 0

    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if row[name_col]:
            n = str(row[name_col]).strip()
            if n and n not in new_names:
                new_names.add(n)
                count += 1

    DOMAIN_KNOWLEDGE[domain]["names"] = list(new_names)
    wb.close()
    return count


# ── Instance globale ───────────────────────────────────────────
_classifier = None


def get_classifier():
    global _classifier
    if _classifier is None:
        _classifier = AlarmClassifier()
    return _classifier


def reset_classifier():
    global _classifier
    _classifier = None
