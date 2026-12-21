-- Join transfers into one stay. If the previous claim ended in a transfer (status 02)
-- and this one starts by the next day, both are the same episode of care.
-- The stay belongs to the hospital that finally discharged the patient.
CREATE OR REPLACE TABLE stays AS
WITH ordered AS (
    SELECT *,
           LAG(discharge_date)   OVER w AS prev_discharge,
           LAG(discharge_status) OVER w AS prev_status
    FROM stg_claims
    WINDOW w AS (PARTITION BY patient_id ORDER BY admit_date, discharge_date, claim_id)
), numbered AS (
    SELECT *,
           SUM(CASE WHEN prev_status = '02' AND admit_date <= prev_discharge + INTERVAL 1 DAY
                    THEN 0 ELSE 1 END)
           OVER (PARTITION BY patient_id ORDER BY admit_date, discharge_date, claim_id) AS stay_no
    FROM ordered
)
SELECT patient_id || '-' || stay_no                          AS stay_id,
       patient_id,
       ARG_MAX(hospital_id, (discharge_date, admit_date))      AS hospital_id,
       MIN(admit_date)                                         AS admit_date,
       MAX(discharge_date)                                     AS discharge_date,
       ARG_MAX(discharge_status, (discharge_date, admit_date)) AS discharge_status,
       ARG_MIN(admission_type, (admit_date, discharge_date))   AS admission_type,
       ARG_MIN(claim_id, (admit_date, discharge_date))         AS first_claim_id,
       COUNT(*)                                                AS n_claims
FROM numbered
GROUP BY patient_id, stay_no;

CREATE OR REPLACE TABLE stay_claims AS
SELECT s.stay_id, c.claim_id
FROM stays s
JOIN stg_claims c ON c.patient_id = s.patient_id
                 AND c.admit_date BETWEEN s.admit_date AND s.discharge_date
                 AND c.discharge_date <= s.discharge_date;
