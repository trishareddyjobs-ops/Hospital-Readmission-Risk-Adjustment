"""Create synthetic inpatient claims with KNOWN hospital quality effects.

No real patients or hospitals. Six hospitals are made worse and six better, so the
analysis can be scored against the truth. The truth is saved to ground_truth.csv and
is read only by evaluate.py, never by the models.
"""
import numpy as np
import pandas as pd

from .config import DATA, DATA_END, DATA_START, SEED

# condition: (ICD-10 code, prevalence at age 75, log-odds effect on readmission)
CHRONIC = {
    "mi": ("I252", .09, .15), "chf": ("I509", .20, .40), "pvd": ("I739", .09, .15),
    "cvd": ("I693", .09, .15), "dementia": ("F039", .09, .10), "copd": ("J449", .20, .28),
    "rheumatic": ("M069", .04, .10), "peptic_ulcer": ("K279", .02, .10),
    "mild_liver": ("K760", .04, .15), "diabetes": ("E119", .20, .10),
    "diabetes_comp": ("E112", .11, .20), "hemiplegia": ("G819", .02, .25),
    "renal": ("N183", .18, .35), "cancer": ("C509", .08, .30),
    "severe_liver": ("K766", .01, .60), "metastatic": ("C787", .02, .55),
    "hiv": ("B20", .004, .30),
}
# principal diagnosis: (share of admissions, log-odds effect)
PRINCIPAL = {"J189": (.24, .00), "A419": (.22, .20), "N390": (.16, -.05),
             "K922": (.12, .05), "S72001A": (.12, -.20), "I4891": (.14, -.05)}
# Conditions that arise DURING a stay. They must not count as pre-existing illness.
COMPLICATIONS = ["I214", "I639", "K264"]
INTERCEPT = -2.35
N_HOSPITALS, N_PATIENTS = 60, 24000
PLANTED = 0.45   # log-odds, i.e. an odds ratio of about 1.57 (worse) or 0.64 (better)


def logistic(x):
    return 1 / (1 + np.exp(-x))


def generate(seed=SEED):
    rng = np.random.default_rng(seed)
    start, end = pd.Timestamp(DATA_START), pd.Timestamp(DATA_END)
    n_days = (end - start).days

    hosp = pd.DataFrame({"hospital_id": [f"H{i:03d}" for i in range(1, N_HOSPITALS + 1)]})
    weights = rng.lognormal(0, .7, N_HOSPITALS)
    weights /= weights.sum()
    case_mix = rng.normal(0, .5, N_HOSPITALS)            # how sick its patients are
    effect = rng.normal(0, .05, N_HOSPITALS)             # quality: small noise for most
    label = np.array(["average"] * N_HOSPITALS, dtype=object)
    picks = rng.choice(N_HOSPITALS, 12, replace=False)
    effect[picks[:6]] += PLANTED
    label[picks[:6]] = "worse"
    effect[picks[6:]] -= PLANTED
    label[picks[6:]] = "better"
    truth = hosp.assign(true_effect=effect.round(4), true_label=label)
    ids = hosp.hospital_id.to_numpy()

    names = list(CHRONIC)
    codes = [CHRONIC[c][0] for c in names]
    base = np.array([CHRONIC[c][1] for c in names])
    base = np.log(base / (1 - base))
    beta = np.array([CHRONIC[c][2] for c in names])
    p_codes = list(PRINCIPAL)
    p_share = np.array([v[0] for v in PRINCIPAL.values()])
    p_beta = np.array([v[1] for v in PRINCIPAL.values()])

    patients, claims, dx, outpatient = [], [], [], []

    def add_claim(pid, h, admit, disch, status, kind, principal, secondary):
        cid = f"C{len(claims) + 1:07d}"
        claims.append((cid, pid, ids[h], admit, disch, status, kind))
        dx.append((cid, 1, principal, "Y"))
        for k, (code, poa) in enumerate(secondary, 2):
            dx.append((cid, k, code, poa))

    for i in range(N_PATIENTS):
        pid = f"P{i + 1:06d}"
        home = rng.choice(N_HOSPITALS, p=weights)
        age = float(np.clip(rng.normal(77, 7.5), 65, 100))
        male = rng.random() < .46
        latent = rng.normal()
        has = rng.random(len(names)) < logistic(
            base + .03 * (age - 75) + case_mix[home] + .5 * latent)
        frailty = rng.normal(0, .4)     # real risk that claims data cannot see
        patients.append((pid, start - pd.Timedelta(days=int(age * 365.25)), "M" if male else "F"))
        for year in range(3):
            for j in np.flatnonzero(has):
                if rng.random() < .8:
                    outpatient.append((pid, int(year * 365 + rng.integers(365)), codes[j]))
        risk = INTERCEPT + .12 * (age - 77) / 10 + .05 * male + beta @ has + frailty

        day, h, kind = int(rng.integers(100, n_days)), home, "EMERGENCY"
        while day <= n_days:
            los = 1 + int(rng.gamma(2, 2))
            out = day + los
            if out > n_days:
                break
            pr = rng.choice(len(p_codes), p=p_share)
            sec = [(codes[j], "Y") for j in np.flatnonzero(has) if rng.random() < .75]
            if rng.random() < .04:
                sec.append((COMPLICATIONS[rng.integers(3)], "N"))
            died = rng.random() < .025
            status = "20" if died else ("07" if rng.random() < .01 else "01")
            if rng.random() < .03 and los >= 2:        # transferred in from elsewhere
                other = (h + 1 + rng.integers(N_HOSPITALS - 1)) % N_HOSPITALS
                add_claim(pid, other, day, day + 1, "02", kind, p_codes[pr], sec)
                add_claim(pid, h, day + 1, out, status, kind, p_codes[pr], sec)
            else:
                add_claim(pid, h, day, out, status, kind, p_codes[pr], sec)
            if died:
                break
            u = rng.random()
            p = logistic(risk + p_beta[pr] + effect[h])
            if u < p:                                   # unplanned 30-day readmission
                day, kind = out + 1 + int(min(rng.exponential(11), 29)), "EMERGENCY"
            elif u < p + .02:                           # planned return
                day, kind = out + int(rng.integers(5, 31)), "ELECTIVE"
            elif rng.random() < .30:                    # unrelated later admission
                day, kind = out + 31 + int(rng.exponential(200)), "EMERGENCY"
            else:
                break
            h = h if rng.random() < .8 else rng.choice(N_HOSPITALS, p=weights)

    patients = pd.DataFrame(patients, columns=["patient_id", "birth_date", "sex"])
    claims = pd.DataFrame(claims, columns=["claim_id", "patient_id", "hospital_id", "admit_date",
                                           "discharge_date", "discharge_status", "admission_type"])
    outpatient = pd.DataFrame(outpatient, columns=["patient_id", "service_date", "dx_code"])
    # Deliberate data errors for the staging step to clean up.
    bad = claims.sample(40, random_state=seed).index
    claims.loc[bad, "discharge_date"] = claims.loc[bad, "admit_date"] - 3
    claims = pd.concat([claims, claims.sample(frac=.01, random_state=seed)], ignore_index=True)
    for frame, cols in ((claims, ["admit_date", "discharge_date"]), (outpatient, ["service_date"])):
        for c in cols:
            frame[c] = start + pd.to_timedelta(frame[c], unit="D")
    dx = pd.DataFrame(dx, columns=["claim_id", "dx_position", "dx_code", "present_on_admission"])
    return {"patients": patients, "inpatient_claims": claims, "inpatient_dx": dx,
            "outpatient_dx": outpatient, "ground_truth": truth}


def main():
    DATA.mkdir(exist_ok=True)
    for name, frame in generate().items():
        frame.to_csv(DATA / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(f"  {name:<18}{len(frame):>9,} rows")
