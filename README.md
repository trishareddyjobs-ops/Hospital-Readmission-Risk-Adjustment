# Risk-Adjusted Hospital Readmissions

Which hospitals have more 30-day readmissions than their patient mix explains?

Raw readmission rates are unfair to hospitals that treat sicker patients. This project
estimates how many readmissions each hospital *should* have had, given its patients, and
compares that with how many it *actually* had (the O/E ratio).

> **All data is synthetic.** The project generates its own claims for 60 invented hospitals.
> No real patients or hospitals are included, and this is a personal portfolio project.

![Funnel plot](results/figures/01_funnel_plot.png)

## Key results

- 26,172 index stays, 15.5% readmitted within 30 days
- 12 hospitals were secretly made better or worse. Averaged over 20 random datasets at 95% limits:

| Method | Planted hospitals found | False alarms (of 48) |
|---|---|---|
| Raw readmission rate | 8.4 of 12 | 10.8 |
| **Risk-adjusted O/E ratio** | **9.2 of 12** | **3.8** |

Risk adjustment finds slightly more of the true outliers and cuts false alarms by about two thirds.
Full write-up: [results/SUMMARY.md](results/SUMMARY.md)

## Run it

You need Python 3.11 or newer. Nothing else has to be installed: DuckDB runs the SQL inside Python.

**Windows**
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run_all.py
```

**Mac or Linux**
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

Then, if you want:

```
streamlit run dashboard/app.py    # interactive dashboard
python -m pytest                  # 11 tests
python run_robustness.py          # repeat on 20 random datasets, takes a few minutes
```

## How it works

| Step | File | What happens |
|---|---|---|
| 1 | `src/generate_data.py` | Creates patients, claims and diagnoses, including duplicates and bad dates |
| 2 | `sql/01` to `sql/05` | Cleans claims, joins transfers, applies exclusions, flags readmissions and 17 Charlson conditions |
| 3 | `src/model.py` | Logistic regression, O/E ratios, hierarchical model |
| 4 | `src/evaluate.py` | Scores each method against the hospitals that were planted |
| 5 | `src/report.py` | Draws charts and writes the summary |

## Main decisions

- **Unplanned readmissions to any hospital count**, on days 1 to 30 after discharge.
- **Transfers are one stay**, credited to the hospital that finally discharged the patient.
- **Only illness present on admission counts.** Complications during the stay may reflect the
  hospital's care, so adjusting for them would hide poor quality.
- **Prior admissions are not in the risk model.** An earlier readmission may have been caused
  by the same hospital.
- **Two outlier limits.** 95% means "watch", 99.8% means "investigate".
- **The hierarchical model** pulls small hospitals toward the average, because their ratios swing by chance.

## Tools

SQL (DuckDB), Python, pandas, statsmodels, scikit-learn, Matplotlib, Plotly, Streamlit, pytest

## Limitations

- Synthetic data follows the same type of model used in the analysis. Real claims would be messier.
- Social risk factors are not included.
- Planned readmissions are simplified to elective admissions, unlike the full CMS algorithm.
- A high O/E ratio is a reason to investigate, not proof of poor care.

## Next step

Replace the generated files with CMS DE-SynPUF claims. That data uses ICD-9 codes and has no
present-on-admission flag, so the diagnosis mapping and comorbidity rule would need changes.

## Reference

Comorbidity code groups follow Quan et al., "Coding algorithms for defining comorbidities in
ICD-9-CM and ICD-10 administrative data", *Medical Care*, 2005, with original Charlson weights.
