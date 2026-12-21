"""Load the raw files into DuckDB, run the SQL, and check the result."""
import duckdb

from .config import CHARLSON, CONDITIONS, DATA, DATA_END, DB, INDEX_START, SQL, TABLES

RAW = ["patients", "inpatient_claims", "inpatient_dx", "outpatient_dx"]


def run_sql(con):
    flags = ",\n       ".join(
        f"MAX(CASE WHEN s.condition = '{c}' THEN 1 ELSE 0 END) AS {c}" for c in CONDITIONS)
    for path in sorted(SQL.glob("*.sql")):
        text = path.read_text(encoding="utf-8")
        for key, value in {"index_start": INDEX_START, "data_end": DATA_END, "flags": flags}.items():
            text = text.replace("{" + key + "}", value)
        con.execute(text)


CHECKS = {
    "One row per index stay":
        "SELECT COUNT(*) - COUNT(DISTINCT stay_id) FROM analytic",
    "No stays lost between cohort and model table":
        "SELECT ABS((SELECT COUNT(*) FROM cohort) - (SELECT COUNT(*) FROM analytic))",
    "No missing model inputs":
        "SELECT COUNT(*) FROM analytic WHERE age IS NULL OR male IS NULL OR principal_dx IS NULL",
    "Every patient is 65 or older":
        "SELECT COUNT(*) FROM analytic WHERE age < 65",
    "No overlapping stays for the same patient":
        "SELECT COUNT(*) FROM stays a JOIN stays b ON a.patient_id = b.patient_id "
        "AND a.stay_id < b.stay_id AND a.admit_date < b.discharge_date AND b.admit_date < a.discharge_date",
    "Every stay has 30 days of follow-up":
        f"SELECT COUNT(*) FROM cohort WHERE discharge_date > DATE '{DATA_END}' - INTERVAL 30 DAY",
}


def main():
    DB.unlink(missing_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))
    for name in RAW:
        types = ", types={'discharge_status': 'VARCHAR'}" if name == "inpatient_claims" else ""
        con.execute(f"CREATE TABLE raw_{name} AS SELECT * FROM "
                    f"read_csv('{(DATA / (name + '.csv')).as_posix()}', header=true{types})")
    con.execute(f"CREATE TABLE ref_charlson AS SELECT * FROM read_csv('{CHARLSON.as_posix()}', header=true)")
    run_sql(con)

    failures = {k: con.execute(q).fetchone()[0] for k, q in CHECKS.items()}
    with open(TABLES / "data_quality_checks.csv", "w", encoding="utf-8") as f:
        f.write("check,failing_rows,status\n")
        for k, v in failures.items():
            f.write(f"{k},{v},{'PASS' if v == 0 else 'FAIL'}\n")
    if any(failures.values()):
        raise ValueError(f"Data quality checks failed: {failures}")

    flow = con.execute("""
        SELECT 'Raw claims' AS step, COUNT(*) AS n FROM raw_inpatient_claims
        UNION ALL SELECT 'Claims after cleaning', COUNT(*) FROM stg_claims
        UNION ALL SELECT 'Stays after joining transfers', COUNT(*) FROM stays
        UNION ALL (SELECT CASE WHEN cohort_status = 'Included' THEN 'Final index stays'
                   ELSE 'Excluded: ' || cohort_status[3:] END, COUNT(*)
                   FROM stay_status GROUP BY cohort_status ORDER BY cohort_status)""").df()
    flow.to_csv(TABLES / "cohort_flow.csv", index=False)
    print(flow.to_string(index=False))
    con.close()
