# Results summary

> **Synthetic data.** Every patient and hospital here is computer-generated. These results
> show that the method works. They say nothing about real hospitals.

## Question
Which hospitals have more 30-day readmissions than their patient mix explains?

## Main findings
- The study covers **26,172 hospital stays** by 17,731 patients at 60 hospitals.
  Overall, **15.5%** were readmitted within 30 days.
- After risk adjustment, **7 hospitals were worse than expected** and
  **7 were better** (95% limits).
  At the stricter 99.8% limits, 3 were worse and 2 better.
- Ranking on raw rates misplaces hospitals: 23 of 60 moved 10 or more places after adjustment.

![Funnel plot](figures/01_funnel_plot.png)

## Hospitals outside the 95% limits
| Hospital | Stays | Observed | Expected | Raw rate | O/E | Result |
|---|---|---|---|---|---|---|
| H041 | 595 | 134 | 88.3 | 22.5% | 1.52 | Worse than expected (99.8%) |
| H006 | 173 | 43 | 28.8 | 24.9% | 1.50 | Worse than expected (95%) |
| H036 | 833 | 169 | 113.5 | 20.3% | 1.49 | Worse than expected (99.8%) |
| H044 | 403 | 96 | 70.0 | 23.8% | 1.37 | Worse than expected (99.8%) |
| H045 | 410 | 73 | 56.1 | 17.8% | 1.30 | Worse than expected (95%) |
| H023 | 867 | 162 | 130.5 | 18.7% | 1.24 | Worse than expected (95%) |
| H004 | 715 | 145 | 120.0 | 20.3% | 1.21 | Worse than expected (95%) |
| H051 | 457 | 61 | 77.4 | 13.4% | 0.79 | Better than expected (95%) |
| H033 | 253 | 25 | 37.0 | 9.9% | 0.68 | Better than expected (95%) |
| H010 | 207 | 19 | 31.0 | 9.2% | 0.61 | Better than expected (95%) |
| H016 | 201 | 20 | 33.9 | 10.0% | 0.59 | Better than expected (95%) |
| H008 | 259 | 21 | 36.9 | 8.1% | 0.57 | Better than expected (95%) |
| H024 | 294 | 22 | 42.9 | 7.5% | 0.51 | Better than expected (99.8%) |
| H002 | 154 | 9 | 24.0 | 5.8% | 0.37 | Better than expected (99.8%) |

## Did the method find the right hospitals?
Twelve hospitals were secretly made better or worse when the data was generated.
The models never saw which ones.

| Method | Planted hospitals found | False alarms |
|---|---|---|
| Raw rate, 95% limits | 8 of 12 | 12 of 48 |
| Raw rate, 99.8% limits | 6 of 12 | 2 of 48 |
| O/E ratio, 95% limits | 10 of 12 | 4 of 48 |
| O/E ratio, 99.8% limits | 5 of 12 | 0 of 48 |
| Hierarchical model, 95% interval | 8 of 12 | 2 of 48 |

At the same 95% limits, risk adjustment found 10 of 12 planted hospitals with
4 false alarms. Raw rates found 8 with 12.
The 99.8% limits gave 0 false alarms but found only 5: fewer mistakes, more misses.

This dataset was a slightly lucky one. Averaged over 20 random datasets at the 95% limits, O/E found 9.2 of 12 with 3.8 false alarms, and raw rates found 8.4 with 10.8. The main gain is fewer false alarms.

## Is the risk model good enough?
| Model | C-statistic | Calibration slope (ideal 1.0) |
|---|---|---|
| Age and sex only | 0.541 | 0.94 |
| Age, sex, Charlson score | 0.608 | 0.99 |
| Full model (17 conditions, principal diagnosis) | 0.615 | 0.94 |

The C-statistic of 0.615 is modest: the model cannot say well *which* patient will return.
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
- With 60 hospitals, about 3 would cross the 95% limits by chance alone.
- The hierarchical model uses a fast approximation (variational Bayes) that can make intervals slightly too narrow.
- A high O/E ratio is a reason to investigate, not proof of poor care.
