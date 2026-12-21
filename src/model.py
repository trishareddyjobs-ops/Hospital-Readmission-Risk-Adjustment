"""Patient risk model, O/E ratios, and a hierarchical (random intercept) model."""
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.special import expit
from scipy.stats import norm
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

from .config import CONDITIONS, DB, SEED, TABLES

Z95, Z998 = norm.ppf(.975), norm.ppf(.999)


def features(df):
    """Patient risk only. Hospital traits are left out on purpose."""
    X = pd.DataFrame({"age_per_10y": (df.age - df.age.mean()) / 10, "male": df.male})
    X[CONDITIONS] = df[CONDITIONS]
    dx = pd.get_dummies(df.principal_dx, prefix="dx", dtype=float).drop(columns="dx_J189")
    return pd.concat([X, dx], axis=1).astype(float)


def cross_validate(X, y, groups):
    """Out-of-sample predictions. All stays of a patient stay in the same fold."""
    X, p = sm.add_constant(X), np.zeros(len(y))
    for train, test in GroupKFold(5).split(X, y, groups):
        m = sm.Logit(y.iloc[train], X.iloc[train]).fit(disp=0)
        p[test] = m.predict(X.iloc[test])
    return p


def validation_metrics(y, p):
    lp = np.log(p / (1 - p))
    fit = sm.Logit(y, sm.add_constant(lp)).fit(disp=0).params
    return {"c_statistic": roc_auc_score(y, p), "brier": brier_score_loss(y, p),
            "calibration_slope": float(np.asarray(fit)[1]),
            "mean_predicted": float(np.mean(p)), "mean_observed": float(np.mean(y))}


def hospital_table(hospital, y, p):
    """Observed vs expected. Variance uses each patient's own risk, not one average."""
    d = pd.DataFrame({"hospital_id": np.asarray(hospital), "y": np.asarray(y), "p": np.asarray(p)})
    d["var"] = d.p * (1 - d.p)
    h = d.groupby("hospital_id").agg(stays=("y", "size"), observed=("y", "sum"),
                                     expected=("p", "sum"), var=("var", "sum")).reset_index()
    h["raw_rate"] = h.observed / h.stays
    h["oe_ratio"] = h.observed / h.expected
    h["z"] = (h.observed - h.expected) / np.sqrt(h["var"])
    side = np.where(h.z > 0, "Worse", "Better")
    h["flag"] = np.select([h.z.abs() > Z998, h.z.abs() > Z95],
                          [np.char.add(side, " than expected (99.8%)"),
                           np.char.add(side, " than expected (95%)")], "As expected")
    return h


def hierarchical(X, y, hospital):
    """Random intercept per hospital, fitted by variational Bayes.

    Predicted uses the hospital's own intercept; expected uses the average hospital's.
    """
    ids = np.sort(hospital.unique())
    exog = sm.add_constant(X).to_numpy()
    Z = (hospital.to_numpy()[:, None] == ids).astype(float)
    np.random.seed(SEED)   # statsmodels draws its starting values from numpy
    fit = BinomialBayesMixedGLM(y.to_numpy(), exog, Z, np.zeros(len(ids), int),
                                vcp_p=1, fe_p=2).fit_vb()
    lp = exog @ fit.fe_mean
    rng, base, rows = np.random.default_rng(SEED), y.mean(), []
    for j, h in enumerate(ids):
        rows_h = lp[hospital.to_numpy() == h]
        expected = expit(rows_h).sum()
        draws = rng.normal(fit.vc_mean[j], fit.vc_sd[j], 1000)
        ratio = expit(rows_h[:, None] + draws).sum(0) / expected
        pe = expit(rows_h + fit.vc_mean[j]).sum() / expected
        rows.append((h, fit.vc_mean[j], pe, np.quantile(ratio, .025),
                     np.quantile(ratio, .975), pe * base))
    out = pd.DataFrame(rows, columns=["hospital_id", "random_effect", "pe_ratio", "pe_low",
                                      "pe_high", "risk_standardized_rate"])
    return out, float(np.exp(fit.vcp_mean[0]))


def main():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("SELECT * FROM analytic ORDER BY stay_id").df()
    con.close()
    X, y = features(df), df.readmit_30d

    # 1. Does the detailed model beat simpler ones? (out of sample)
    sets = {"Age and sex only": X[["age_per_10y", "male"]],
            "Age, sex, Charlson score": X[["age_per_10y", "male"]].assign(charlson=df.charlson_score.astype(float)),
            "Full model (17 conditions, principal diagnosis)": X}
    metrics = []
    for name, cols in sets.items():
        cv = cross_validate(cols, y, df.patient_id)
        metrics.append({"model": name, **validation_metrics(y, cv)})
    pd.DataFrame(metrics).round(4).to_csv(TABLES / "model_validation.csv", index=False)
    cal = pd.DataFrame({"p": cv, "y": y}).assign(decile=lambda d: pd.qcut(d.p, 10, labels=False) + 1)
    cal = cal.groupby("decile").agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
    cal.reset_index().round(4).to_csv(TABLES / "calibration.csv", index=False)

    # 2. Final risk model. Patients can appear more than once, so errors are clustered.
    fit = sm.Logit(y, sm.add_constant(X)).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(df.patient_id)[0]})
    ci = fit.conf_int()
    pd.DataFrame({"variable": fit.params.index, "odds_ratio": np.exp(fit.params),
                  "ci_low": np.exp(ci[0]), "ci_high": np.exp(ci[1]), "p_value": fit.pvalues}
                 ).iloc[1:].round(4).to_csv(TABLES / "risk_factors.csv", index=False)

    # 3. Hospital results
    table = hospital_table(df.hospital_id, y, fit.predict(sm.add_constant(X)))
    hier, sd = hierarchical(X, y, df.hospital_id)
    table = table.merge(hier, on="hospital_id").merge(
        df.groupby("hospital_id").charlson_score.mean().rename("mean_charlson").reset_index())
    table["rank_raw"] = table.raw_rate.rank(ascending=False, method="first").astype(int)
    table["rank_adjusted"] = table.pe_ratio.rank(ascending=False, method="first").astype(int)
    table.sort_values("rank_adjusted").round(4).to_csv(TABLES / "hospital_results.csv", index=False)
    pd.DataFrame([{"index_stays": len(df), "patients": df.patient_id.nunique(),
                   "hospitals": len(table), "readmission_rate": y.mean(),
                   "between_hospital_sd": sd}]).round(4).to_csv(TABLES / "overview.csv", index=False)
    print(pd.DataFrame(metrics).round(3).to_string(index=False))
    print(table.flag.value_counts().to_string())
