"""Score the methods against the hospital effects planted in the synthetic data."""
import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

from .config import DATA, TABLES


def main():
    h = pd.read_csv(TABLES / "hospital_results.csv").merge(pd.read_csv(DATA / "ground_truth.csv"))
    rate = h.observed.sum() / h.stays.sum()
    raw_z = (h.raw_rate - rate) / np.sqrt(rate * (1 - rate) / h.stays)

    def score(name, z, estimate, cut):
        called = np.where(z > cut, "worse", np.where(z < -cut, "better", "average"))
        special = h.true_label != "average"
        return {"method": name, "planted_found": int((special & (called == h.true_label)).sum()),
                "planted_total": int(special.sum()),
                "false_alarms": int((~special & (called != "average")).sum()),
                "average_total": int((~special).sum()),
                "correlation_with_truth": spearmanr(estimate, h.true_effect)[0]}

    c95, c998 = norm.ppf(.975), norm.ppf(.999)
    hier = np.where(h.pe_low > 1, 9, np.where(h.pe_high < 1, -9, 0))
    out = pd.DataFrame([
        score("Raw rate, 95% limits", raw_z, h.raw_rate, c95),
        score("Raw rate, 99.8% limits", raw_z, h.raw_rate, c998),
        score("O/E ratio, 95% limits", h.z, h.oe_ratio, c95),
        score("O/E ratio, 99.8% limits", h.z, h.oe_ratio, c998),
        score("Hierarchical model, 95% interval", hier, h.pe_ratio, 1)]).round(3)
    out.to_csv(TABLES / "method_comparison.csv", index=False)
    h[h.true_label != "average"][["hospital_id", "true_label", "stays", "raw_rate", "oe_ratio", "z",
                                  "flag", "pe_ratio"]].to_csv(TABLES / "planted_hospitals.csv", index=False)
    print(out.to_string(index=False))
