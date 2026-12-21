"""Start with: streamlit run dashboard/app.py"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

T = Path(__file__).resolve().parents[1] / "results" / "tables"
COLORS = {"Worse": ("#ec4647", "triangle-up"), "As expected": ("#9c9c9c", "circle"),
          "Better": ("#257de0", "triangle-down")}

st.set_page_config(page_title="Hospital readmissions", layout="wide")
st.title("Risk-adjusted hospital readmissions")
st.caption("Synthetic data. These are not real patients or hospitals.")

if not (T / "hospital_results.csv").exists():
    st.error("No results found. Run `python run_all.py` first.")
    st.stop()
h = pd.read_csv(T / "hospital_results.csv")
o = pd.read_csv(T / "overview.csv").iloc[0]
h["group"] = h.flag.where(h.flag == "As expected", h.flag.str.split().str[0])

a, b, c, d = st.columns(4)
a.metric("Hospital stays", f"{int(o.index_stays):,}")
b.metric("30-day readmission rate", f"{o.readmission_rate:.1%}")
c.metric("Worse than expected", int((h.group == "Worse").sum()))
d.metric("Better than expected", int((h.group == "Better").sum()))

show = st.multiselect("Show hospitals that are", list(COLORS), default=list(COLORS))
view = h[h.group.isin(show)]

fig = go.Figure()
x = np.linspace(h.expected.min() * .8, h.expected.max() * 1.05, 200)
v = (h["var"] / h.expected).mean()
for z, dash, name in ((1.96, "dash", "95% limits"), (3.09, "solid", "99.8% limits")):
    for s in (1, -1):
        fig.add_scatter(x=x, y=1 + s * z * np.sqrt(v / x), mode="lines", name=name, hoverinfo="skip",
                        showlegend=s == 1, line=dict(color="#bbbbbb", width=1.5, dash=dash))
for name, (color, symbol) in COLORS.items():
    g = view[view.group == name]
    fig.add_scatter(x=g.expected, y=g.oe_ratio, mode="markers", name=name, text=g.hospital_id,
                    customdata=g[["observed", "stays"]],
                    marker=dict(color=color, symbol=symbol, size=11, line=dict(color="white", width=1)),
                    hovertemplate="<b>%{text}</b><br>O/E %{y:.2f}<br>Observed %{customdata[0]}, "
                                  "expected %{x:.0f}<br>Stays %{customdata[1]}<extra></extra>")
fig.add_hline(y=1, line_color="#666666", line_width=1)
fig.update_layout(title="Funnel plot", xaxis_title="Expected readmissions",
                  yaxis_title="Observed / expected", height=480)
st.plotly_chart(fig)

st.subheader("Look up one hospital")
r = h.set_index("hospital_id").loc[st.selectbox("Hospital", sorted(h.hospital_id))]
a, b, c, d = st.columns(4)
a.metric("Observed readmissions", int(r.observed))
b.metric("Expected readmissions", f"{r.expected:.1f}")
c.metric("O/E ratio", f"{r.oe_ratio:.2f}")
d.metric("Average Charlson score", f"{r.mean_charlson:.2f}")
st.write(f"**{r.flag}.** Rank on raw rate: {int(r.rank_raw)}. Rank after adjustment: "
         f"{int(r.rank_adjusted)} (1 is the highest readmission level).")

st.subheader("All hospitals")
st.dataframe(view[["hospital_id", "stays", "observed", "expected", "raw_rate", "oe_ratio", "pe_ratio",
                   "flag", "rank_raw", "rank_adjusted"]], hide_index=True)
