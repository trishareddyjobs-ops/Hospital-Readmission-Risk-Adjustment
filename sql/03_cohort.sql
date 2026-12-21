-- Give each stay the FIRST exclusion reason that applies, then keep the clean ones.
CREATE OR REPLACE TABLE stay_status AS
SELECT s.*,
       CASE WHEN admit_date < DATE '{index_start}'                             THEN '1 No 12-month lookback'
            WHEN discharge_status = '20'                                       THEN '2 Died in hospital'
            WHEN discharge_status = '07'                                       THEN '3 Left against medical advice'
            WHEN discharge_status = '02'                                       THEN '4 Transfer with no receiving claim'
            WHEN discharge_date > DATE '{data_end}' - INTERVAL 30 DAY          THEN '5 Less than 30 days follow-up'
            ELSE 'Included' END AS cohort_status
FROM stays s;

-- Outcome: any UNPLANNED admission, at any hospital, 1 to 30 days after discharge.
CREATE OR REPLACE TABLE cohort AS
SELECT i.stay_id, i.patient_id, i.hospital_id, i.admit_date, i.discharge_date,
       DATE_DIFF('day', p.birth_date, i.admit_date) / 365.25 AS age,
       CASE WHEN p.sex = 'M' THEN 1 ELSE 0 END               AS male,
       d.dx_code                                             AS principal_dx,
       CASE WHEN EXISTS (
            SELECT 1 FROM stays r
            WHERE r.patient_id = i.patient_id
              AND r.stay_id <> i.stay_id
              AND r.admission_type <> 'ELECTIVE'
              AND r.admit_date >  i.discharge_date
              AND r.admit_date <= i.discharge_date + INTERVAL 30 DAY
       ) THEN 1 ELSE 0 END                                   AS readmit_30d
FROM stay_status i
JOIN raw_patients p USING (patient_id)
JOIN raw_inpatient_dx d ON d.claim_id = i.first_claim_id AND d.dx_position = 1
WHERE i.cohort_status = 'Included';
