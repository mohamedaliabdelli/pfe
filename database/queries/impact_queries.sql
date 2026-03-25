USE incidents_reseau;

-- nbr total
SELECT COUNT(*) AS total_incidents
FROM impact_service;

-- severity
SELECT
    severity,
    COUNT(*) AS nombre,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM impact_service), 2) AS pourcentage
FROM impact_service
WHERE severity != 'Severity'
GROUP BY severity
ORDER BY nombre DESC;

-- status
SELECT
    clearance_status,
    COUNT(*) AS nombre
FROM impact_service
GROUP BY clearance_status;

-- top site impacté
SELECT
    bbu_name AS site,
    COUNT(*) AS total,
    COUNT(DISTINCT cell_name) AS cellules_impactees,
    SUM(CASE WHEN clearance_status = 'Uncleared' THEN 1 ELSE 0 END) AS actifs
FROM impact_service
WHERE bbu_name IS NOT NULL
GROUP BY bbu_name
ORDER BY total DESC
LIMIT 10;

-- alrm plsu frequente
SELECT
    name AS type_alarme,
    COUNT(*) AS nombre,
    SUM(CASE WHEN clearance_status = 'Uncleared' THEN 1 ELSE 0 END) AS actifs
FROM impact_service
GROUP BY name
ORDER BY nombre DESC
LIMIT 10;

-- incidents par mois
SELECT
    DATE_FORMAT(first_occurred, '%Y-%m') AS mois,
    COUNT(*) AS nombre,
    SUM(CASE WHEN clearance_status = 'Cleared' THEN 1 ELSE 0 END) AS resolus
FROM impact_service
WHERE first_occurred IS NOT NULL
GROUP BY mois
ORDER BY mois DESC;

-- incident actif
SELECT
    id, bbu_name, cell_name, name,
    severity, first_occurred,
    TIMESTAMPDIFF(HOUR, first_occurred, NOW()) AS heures_depuis,
    operation_impact_flag
FROM impact_service
WHERE clearance_status = 'Uncleared'
  AND operation_impact_flag = 'Yes'
ORDER BY first_occurred ASC;

-- taux resolution
SELECT
    bbu_name AS site,
    COUNT(*) AS total,
    SUM(CASE WHEN clearance_status = 'Cleared' THEN 1 ELSE 0 END) AS resolus,
    ROUND(SUM(CASE WHEN clearance_status = 'Cleared' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS taux_resolution
FROM impact_service
WHERE bbu_name IS NOT NULL
GROUP BY bbu_name
ORDER BY taux_resolution ASC
LIMIT 15;

-- alrm non resolu dans 24h
SELECT
    id, bbu_name, cell_name, name, severity,
    first_occurred,
    TIMESTAMPDIFF(HOUR, first_occurred, NOW()) AS heures_depuis
FROM impact_service
WHERE clearance_status = 'Uncleared'
  AND first_occurred < DATE_SUB(NOW(), INTERVAL 24 HOUR)
ORDER BY first_occurred ASC;

-- resume global
SELECT
    COUNT(*)                                                                        AS total,
    SUM(CASE WHEN clearance_status = 'Cleared'   THEN 1 ELSE 0 END)                AS resolus,
    SUM(CASE WHEN clearance_status = 'Uncleared' THEN 1 ELSE 0 END)                AS actifs,
    SUM(CASE WHEN severity = 'Major'             THEN 1 ELSE 0 END)                AS major,
    SUM(CASE WHEN severity = 'Minor'             THEN 1 ELSE 0 END)                AS minor,
    SUM(CASE WHEN operation_impact_flag = 'Yes'  THEN 1 ELSE 0 END)                AS impact_operationnel,
    ROUND(SUM(CASE WHEN clearance_status = 'Cleared' THEN 1 ELSE 0 END) * 100.0
          / COUNT(*), 1)                                                            AS taux_resolution_pct
FROM impact_service;