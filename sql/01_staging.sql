-- Clean the raw claims: remove exact duplicates and impossible dates.
CREATE OR REPLACE TABLE stg_claims AS
SELECT DISTINCT claim_id, patient_id, hospital_id, admit_date, discharge_date,
       discharge_status, admission_type
FROM raw_inpatient_claims
WHERE discharge_date >= admit_date;
