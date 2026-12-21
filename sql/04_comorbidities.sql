-- Diagnoses known BEFORE the index stay's treatment began:
--   a) outpatient and inpatient diagnoses in the previous 12 months
--   b) secondary diagnoses on the index stay marked present on admission
CREATE OR REPLACE TABLE evidence AS
SELECT c.stay_id, o.dx_code
FROM cohort c JOIN raw_outpatient_dx o ON o.patient_id = c.patient_id
 AND o.service_date >= c.admit_date - INTERVAL 365 DAY AND o.service_date < c.admit_date
UNION
SELECT c.stay_id, d.dx_code
FROM cohort c JOIN stg_claims q ON q.patient_id = c.patient_id
 AND q.discharge_date >= c.admit_date - INTERVAL 365 DAY AND q.discharge_date < c.admit_date
JOIN raw_inpatient_dx d ON d.claim_id = q.claim_id
UNION
SELECT c.stay_id, d.dx_code
FROM cohort c JOIN stay_claims sc USING (stay_id)
JOIN raw_inpatient_dx d ON d.claim_id = sc.claim_id
WHERE d.dx_position > 1 AND d.present_on_admission = 'Y';

CREATE OR REPLACE TABLE stay_conditions AS
SELECT DISTINCT e.stay_id, m.condition, m.weight
FROM evidence e JOIN ref_charlson m ON starts_with(e.dx_code, m.icd10_prefix);

-- Hierarchy: a severe form replaces the mild form of the same disease.
CREATE OR REPLACE TABLE stay_conditions_final AS
SELECT s.* FROM stay_conditions s
WHERE NOT EXISTS (
    SELECT 1 FROM stay_conditions t
    WHERE t.stay_id = s.stay_id AND (s.condition, t.condition) IN (
        ('diabetes', 'diabetes_comp'), ('mild_liver', 'severe_liver'), ('cancer', 'metastatic')));
