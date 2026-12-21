-- One row per index stay, ready for modeling. The flags are one 0/1 column per condition.
CREATE OR REPLACE TABLE analytic AS
SELECT c.*,
       COALESCE(SUM(s.weight), 0) AS charlson_score,
       {flags}
FROM cohort c LEFT JOIN stay_conditions_final s USING (stay_id)
GROUP BY ALL
ORDER BY c.stay_id;
