"""Small hand-made examples where the right answer is known."""
import duckdb
import numpy as np
import pandas as pd
import pytest

from src.build_cohort import run_sql
from src.config import CHARLSON
from src.model import hospital_table


def build(claims, dx=(), outpatient=()):
    con = duckdb.connect()
    con.execute("CREATE TABLE raw_patients (patient_id VARCHAR, birth_date DATE, sex VARCHAR)")
    con.execute("CREATE TABLE raw_inpatient_claims (claim_id VARCHAR, patient_id VARCHAR, hospital_id VARCHAR,"
                " admit_date DATE, discharge_date DATE, discharge_status VARCHAR, admission_type VARCHAR)")
    con.execute("CREATE TABLE raw_inpatient_dx (claim_id VARCHAR, dx_position INT, dx_code VARCHAR,"
                " present_on_admission VARCHAR)")
    con.execute("CREATE TABLE raw_outpatient_dx (patient_id VARCHAR, service_date DATE, dx_code VARCHAR)")
    con.execute(f"CREATE TABLE ref_charlson AS SELECT * FROM read_csv('{CHARLSON.as_posix()}', header=true)")
    con.execute("INSERT INTO raw_patients VALUES ('P1', '1945-01-01', 'F')")
    for cid, h, a, d, status, kind in claims:
        con.execute("INSERT INTO raw_inpatient_claims VALUES (?, 'P1', ?, ?, ?, ?, ?)", [cid, h, a, d, status, kind])
    for cid in dict.fromkeys(c[0] for c in claims):
        con.execute("INSERT INTO raw_inpatient_dx VALUES (?, 1, 'J189', 'Y')", [cid])
    for row in dx:
        con.execute("INSERT INTO raw_inpatient_dx VALUES (?, ?, ?, ?)", row)
    for row in outpatient:
        con.execute("INSERT INTO raw_outpatient_dx VALUES ('P1', ?, ?)", row)
    run_sql(con)
    return con.execute("SELECT * FROM analytic ORDER BY admit_date").df()


FIRST = ("C1", "H1", "2023-03-01", "2023-03-05", "01", "EMERGENCY")


@pytest.mark.parametrize("admit, kind, expected", [
    ("2023-04-04", "EMERGENCY", 1),    # day 30 counts
    ("2023-04-05", "EMERGENCY", 0),    # day 31 does not
    ("2023-03-20", "ELECTIVE", 0),     # planned return does not
])
def test_readmission_window(admit, kind, expected):
    df = build([FIRST, ("C2", "H2", admit, "2023-04-10", "01", kind)])
    assert df.readmit_30d.iloc[0] == expected


def test_transfer_is_one_stay_owned_by_the_last_hospital():
    df = build([("C1", "H1", "2023-03-01", "2023-03-02", "02", "EMERGENCY"),
                ("C2", "H2", "2023-03-02", "2023-03-08", "01", "EMERGENCY")])
    assert len(df) == 1
    assert df.hospital_id[0] == "H2"
    assert df.readmit_30d[0] == 0


def test_duplicates_and_impossible_dates_are_removed():
    df = build([FIRST, FIRST, ("C3", "H1", "2023-06-10", "2023-06-01", "01", "EMERGENCY")])
    assert len(df) == 1


def test_exclusions():
    assert len(build([("C1", "H1", "2023-03-01", "2023-03-05", "20", "EMERGENCY")])) == 0   # died
    assert len(build([("C1", "H1", "2022-06-01", "2022-06-05", "01", "EMERGENCY")])) == 0   # no lookback
    assert len(build([("C1", "H1", "2024-12-10", "2024-12-15", "01", "EMERGENCY")])) == 0   # no follow-up


def test_complications_do_not_count_as_existing_illness():
    df = build([FIRST], dx=[("C1", 2, "I214", "N"), ("C1", 3, "I509", "Y")])
    assert df.mi[0] == 0
    assert df.chf[0] == 1


def test_severe_form_replaces_mild_form():
    df = build([FIRST], outpatient=[("2023-01-10", "E119"), ("2023-01-10", "E112")])
    assert (df.diabetes[0], df.diabetes_comp[0], df.charlson_score[0]) == (0, 1, 2)


def test_old_and_future_diagnoses_are_ignored():
    df = build([FIRST], outpatient=[("2022-02-01", "I509"), ("2023-05-01", "J449")])
    assert df.charlson_score[0] == 0


def test_oe_ratio_by_hand():
    h = hospital_table(["A"] * 100, [1] * 30 + [0] * 70, np.full(100, .2)).iloc[0]
    assert h.oe_ratio == pytest.approx(1.5)
    assert h.z == pytest.approx(10 / 4)          # (30 - 20) / sqrt(100 * .2 * .8)
    assert h.flag == "Worse than expected (95%)"


def test_charlson_prefixes_belong_to_one_condition():
    ref = pd.read_csv(CHARLSON)
    assert ref.icd10_prefix.is_unique
    assert ref.condition.nunique() == 17
