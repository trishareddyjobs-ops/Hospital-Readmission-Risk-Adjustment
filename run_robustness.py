"""Optional: repeat the method test on 20 random datasets (takes a few minutes)."""
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.build_cohort import RAW, run_sql
from src.config import CHARLSON, TABLES
from src.generate_data import generate
from src.model import Z95, Z998, features, hospital_table


def one(seed):
    data = generate(seed)
    con = duckdb.connect()
    for name in RAW:
        frame = data[name]
        con.register("frame", frame)
        con.execute(f"CREATE TABLE raw_{name} AS SELECT * FROM frame")
        con.unregister("frame")
    con.execute(f"CREATE TABLE ref_charlson AS SELECT * FROM read_csv('{CHARLSON.as_posix()}', header=true)")
    run_sql(con)
    df = con.execute("SELECT * FROM analytic ORDER BY stay_id").df()
    con.close()
    X, y = sm.add_constant(features(df)), df.readmit_30d
    h = hospital_table(df.hospital_id, y, sm.Logit(y, X).fit(disp=0).predict(X))
    h = h.merge(data["ground_truth"])
    rate = y.mean()
    raw_z = (h.raw_rate - rate) / np.sqrt(rate * (1 - rate) / h.stays)
    rows = []
    for method, z in (("Raw rate", raw_z), ("O/E ratio", h.z)):
        for limit, cut in (("95%", Z95), ("99.8%", Z998)):
            called = np.where(z > cut, "worse", np.where(z < -cut, "better", "average"))
            special = h.true_label != "average"
            rows.append({"seed": seed, "method": method, "limits": limit,
                         "found": int((special & (called == h.true_label)).sum()),
                         "false_alarms": int((~special & (called != "average")).sum())})
    return rows


if __name__ == "__main__":
    runs = pd.DataFrame([r for s in range(1, 21) for r in one(s)])
    runs.to_csv(TABLES / "robustness_runs.csv", index=False)
    out = runs.groupby(["method", "limits"], sort=False)[["found", "false_alarms"]].agg(["mean", "min", "max"])
    out.columns = ["_".join(c) for c in out.columns]
    out.round(2).reset_index().to_csv(TABLES / "robustness.csv", index=False)
    print("Averages over 20 datasets (12 planted and 48 average hospitals in each)")
    print(out.round(2).to_string())
