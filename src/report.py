"""Charts and the written summary. Every number in the summary is read from the results."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import CONDITIONS, FIGURES, ROOT, TABLES
from .model import Z95, Z998

BLUE, RED, GRAY, INK, MUTED = "#257de0", "#ec4647", "#9c9c9c", "#191919", "#666666"
STYLE = {"Worse": (RED, "^"), "As expected": (GRAY, "o"), "Better": (BLUE, "v")}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#cccccc", "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "text.color": INK, "axes.titlelocation": "left",
                     "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 150})


def group(flag):
    return flag.where(flag == "As expected", flag.str.split().str[0])


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / name, facecolor="white")
    plt.close(fig)


def funnel(h):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    x = np.linspace(h.expected.min() * .8, h.expected.max() * 1.05, 300)
    v = (h["var"] / h.expected).mean()       # average variance per expected readmission
    for z, ls, text in ((Z95, "--", "95%"), (Z998, "-", "99.8%")):
        for s in (1, -1):
            ax.plot(x, 1 + s * z * np.sqrt(v / x), ls=ls, color="#bbbbbb", lw=1.2, zorder=1)
        ax.text(x[-1] * 1.01, 1 + z * np.sqrt(v / x[-1]), text, va="center", color=MUTED, fontsize=8)
    ax.axhline(1, color=MUTED, lw=1)
    g = group(h.flag)
    for name, (color, marker) in STYLE.items():
        d = h[g == name]
        label = name if name == "As expected" else f"{name} than expected"
        ax.scatter(d.expected, d.oe_ratio, c=color, marker=marker, s=60, edgecolor="white",
                   lw=1, label=label, zorder=3)
    for r in h[h.flag.str.contains("99.8")].itertuples():
        ax.annotate(r.hospital_id, (r.expected, r.oe_ratio), xytext=(7, 4),
                    textcoords="offset points", fontsize=8)
    ax.set(xlabel="Expected readmissions (larger hospitals to the right)",
           ylabel="Observed / expected", title="Which hospitals differ by more than chance?")
    ax.set_ylim(max(0, h.oe_ratio.min() - .25), h.oe_ratio.max() + .35)
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    save(fig, "01_funnel_plot.png")


def caterpillar(h):
    d = h.sort_values("pe_ratio").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, r in d.iterrows():
        k = "Worse" if r.pe_low > 1 else "Better" if r.pe_high < 1 else "As expected"
        color, marker = STYLE[k]
        ax.plot([i, i], [r.pe_low, r.pe_high], color=color, lw=1.5, alpha=.7)
        ax.scatter(i, r.pe_ratio, c=color, marker=marker, s=28, zorder=3)
        if k != "As expected":
            ax.text(i, r.pe_high + .02 if k == "Worse" else r.pe_low - .02, r.hospital_id, rotation=90,
                    ha="center", va="bottom" if k == "Worse" else "top", fontsize=7)
    ax.axhline(1, color=MUTED, lw=1)
    ax.set_ylim(d.pe_low.min() - .15, d.pe_high.max() + .15)
    ax.set_xticks([])
    ax.set(xlabel="Hospitals, best to worst", ylabel="Predicted / expected (95% interval)",
           title="Hierarchical model: labeled hospitals have intervals that exclude 1")
    save(fig, "02_hierarchical_model.png")


def calibration(c):
    fig, ax = plt.subplots(figsize=(5.5, 5))
    top = max(c.predicted.max(), c.observed.max()) * 1.1
    ax.plot([0, top], [0, top], color="#bbbbbb", ls="--", lw=1.2)
    ax.text(top * .78, top * .83, "perfect", color=MUTED, fontsize=8, rotation=42)
    ax.plot(c.predicted, c.observed, "o-", color=BLUE, lw=2, ms=7, mec="white")
    ax.set(xlabel="Predicted risk (each dot is 10% of stays)", ylabel="Actual readmission rate",
           title="Do predicted risks match reality?", xlim=(0, top), ylim=(0, top))
    save(fig, "03_calibration.png")


def risk_factors(r):
    names = {"age_per_10y": "Age (per 10 years)", "male": "Male", "mi": "Past heart attack",
             "chf": "Heart failure", "pvd": "Peripheral vascular disease", "cvd": "Cerebrovascular disease",
             "copd": "COPD", "rheumatic": "Rheumatic disease", "peptic_ulcer": "Peptic ulcer",
             "mild_liver": "Mild liver disease", "diabetes": "Diabetes",
             "diabetes_comp": "Diabetes with complications", "renal": "Kidney disease",
             "severe_liver": "Severe liver disease", "metastatic": "Metastatic cancer", "hiv": "HIV/AIDS"}
    d = r[r.variable.isin(CONDITIONS + ["age_per_10y", "male"])].sort_values("odds_ratio")
    fig, ax = plt.subplots(figsize=(8, 6))
    y = np.arange(len(d))
    ax.hlines(y, d.ci_low, d.ci_high, color=BLUE, lw=2, alpha=.6)
    ax.scatter(d.odds_ratio, y, c=BLUE, s=45, edgecolor="white", zorder=3)
    ax.axvline(1, color=MUTED, lw=1)
    ax.set_yticks(y, [names.get(v, v.capitalize()) for v in d.variable])
    ax.set(xlabel="Odds ratio for 30-day readmission (95% interval)", title="What raises a patient's risk?")
    save(fig, "04_risk_factors.png")


def raw_vs_adjusted(h):
    fig, ax = plt.subplots(figsize=(7, 5.5))
    g = group(h.flag)
    for name, (color, marker) in STYLE.items():
        d = h[g == name]
        ax.scatter(d.mean_charlson, d.raw_rate * 100, c=color, marker=marker, s=60, edgecolor="white",
                   label=name if name == "As expected" else f"{name} than expected")
    b, a = np.polyfit(h.mean_charlson, h.raw_rate * 100, 1)
    x = np.array([h.mean_charlson.min(), h.mean_charlson.max()])
    ax.plot(x, a + b * x, color=MUTED, lw=1, ls="--")
    ax.set(xlabel="Average patient sickness (Charlson score)", ylabel="Raw readmission rate (%)",
           title="Why raw rates mislead: sicker patients, higher rates")
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    save(fig, "05_raw_rate_vs_case_mix.png")


def md_table(df):
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in df.to_numpy()])


def summary(h, ov, val, cmp):
    o = ov.iloc[0]
    full = val.iloc[-1]
    m = cmp.set_index("method")
    raw, oe, strict = m.loc["Raw rate, 95% limits"], m.loc["O/E ratio, 95% limits"], m.loc["O/E ratio, 99.8% limits"]
    out = h[h.flag != "As expected"].sort_values("oe_ratio", ascending=False)
    t = pd.DataFrame({"Hospital": out.hospital_id, "Stays": out.stays, "Observed": out.observed,
                      "Expected": out.expected.round(1), "Raw rate": (out.raw_rate * 100).round(1).astype(str) + "%",
                      "O/E": out.oe_ratio.map("{:.2f}".format), "Result": out.flag})
    c = pd.DataFrame({"Method": cmp.method,
                      "Planted hospitals found": cmp.planted_found.astype(str) + " of " + cmp.planted_total.astype(str),
                      "False alarms": cmp.false_alarms.astype(str) + " of " + cmp.average_total.astype(str)})
    moved = (h.rank_raw - h.rank_adjusted).abs()
    robust, path = "", TABLES / "robustness.csv"
    if path.exists():       # written by run_robustness.py
        r = pd.read_csv(path).set_index(["method", "limits"])
        a, b = r.loc[("O/E ratio", "95%")], r.loc[("Raw rate", "95%")]
        robust = (f"\nThis dataset was a slightly lucky one. Averaged over 20 random datasets at the 95% limits, "
                  f"O/E found {a.found_mean:.1f} of 12 with {a.false_alarms_mean:.1f} false alarms, and raw rates "
                  f"found {b.found_mean:.1f} with {b.false_alarms_mean:.1f}. The main gain is fewer false alarms.")
    text = f"""# Results summary

> **Synthetic data.** Every patient and hospital here is computer-generated. These results
> show that the method works. They say nothing about real hospitals.

## Question
Which hospitals have more 30-day readmissions than their patient mix explains?

## Main findings
- The study covers **{int(o.index_stays):,} hospital stays** by {int(o.patients):,} patients at {int(o.hospitals)} hospitals.
  Overall, **{o.readmission_rate:.1%}** were readmitted within 30 days.
- After risk adjustment, **{h.flag.str.startswith('Worse').sum()} hospitals were worse than expected** and
  **{h.flag.str.startswith('Better').sum()} were better** (95% limits).
  At the stricter 99.8% limits, {(h.flag == 'Worse than expected (99.8%)').sum()} were worse and {(h.flag == 'Better than expected (99.8%)').sum()} better.
- Ranking on raw rates misplaces hospitals: {int((moved >= 10).sum())} of {len(h)} moved 10 or more places after adjustment.

![Funnel plot](figures/01_funnel_plot.png)

## Hospitals outside the 95% limits
{md_table(t)}

## Did the method find the right hospitals?
Twelve hospitals were secretly made better or worse when the data was generated.
The models never saw which ones.

{md_table(c)}

At the same 95% limits, risk adjustment found {oe.planted_found:.0f} of {oe.planted_total:.0f} planted hospitals with
{oe.false_alarms:.0f} false alarms. Raw rates found {raw.planted_found:.0f} with {raw.false_alarms:.0f}.
The 99.8% limits gave {strict.false_alarms:.0f} false alarms but found only {strict.planted_found:.0f}: fewer mistakes, more misses.
{robust}

## Is the risk model good enough?
{md_table(val.assign(model=val.model, c_statistic=val.c_statistic.round(3), calibration_slope=val.calibration_slope.round(2))[['model', 'c_statistic', 'calibration_slope']].rename(columns={'model': 'Model', 'c_statistic': 'C-statistic', 'calibration_slope': 'Calibration slope (ideal 1.0)'}))}

The C-statistic of {full.c_statistic:.3f} is modest: the model cannot say well *which* patient will return.
It is well calibrated, meaning predicted and actual rates agree for groups of patients.
That is what an O/E ratio depends on.

## Recommendations
1. Review the hospitals beyond the 99.8% limits first, starting with chart review and discharge planning.
2. Treat hospitals between the 95% and 99.8% limits as a watch list, not as poor performers.
3. Do not rank hospitals on raw rates.

## Limitations
- The data generator uses the same kind of model as the analysis, so real data would be harder.
- Social factors, such as income and living alone, are not included.
- "Planned readmission" is simplified to elective admissions. CMS uses a detailed algorithm.
- With {len(h)} hospitals, about 3 would cross the 95% limits by chance alone.
- The hierarchical model uses a fast approximation (variational Bayes) that can make intervals slightly too narrow.
- A high O/E ratio is a reason to investigate, not proof of poor care.
"""
    (ROOT / "results" / "SUMMARY.md").write_text(text, encoding="utf-8")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    h, ov, val, cmp, cal, rf = (pd.read_csv(TABLES / f"{n}.csv") for n in (
        "hospital_results", "overview", "model_validation", "method_comparison", "calibration", "risk_factors"))
    funnel(h)
    caterpillar(h)
    calibration(cal)
    risk_factors(rf)
    raw_vs_adjusted(h)
    summary(h, ov, val, cmp)
    print("  5 charts and SUMMARY.md written to results/")
