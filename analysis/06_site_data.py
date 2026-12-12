"""Write docs/site_data.js: the numbers behind the showcase website (docs/index.html).

Reads the dbt marts, the calibrated MMM, the budget shift table and the simulator's ground truth.
Run from the project folder: python analysis/06_site_data.py  (about 2 minutes)
"""
import json
import warnings

import duckdb
import numpy as np
import pandas as pd
import xarray as xr
from pymc_marketing.mmm import MMM, BudgetOptimizerWrapper

warnings.filterwarnings("ignore")
con = duckdb.connect("dbt/reloom.duckdb", read_only=True)

# Part 1: geo tests, weekly actual vs expected revenue in the switched-off regions (EUR k)
w = con.sql("""
    select test_id, week_start, period,
        sum(net_revenue_eur) filter (where test_group = 'treatment') as rev_t,
        sum(net_revenue_eur) filter (where test_group = 'control')   as rev_c
    from geo_experiment_weekly group by all order by test_id, week_start
""").df()
geo = {}
for test_id, g in w.groupby("test_id"):
    pre = g[g.period == "pre"]
    g = g.assign(expected=g.rev_c * pre.rev_t.sum() / pre.rev_c.sum())
    g = g[g.week_start >= g[g.period != "pre"].week_start.min() - pd.Timedelta(weeks=16)]
    geo[test_id] = [[str(d.date()), p, round(a / 1000, 1), round(e / 1000, 1)]
                    for d, p, a, e in zip(g.week_start, g.period, g.rev_t, g.expected)]

# Part 2: current and recommended weekly spend (same "now" as 05_budget_shift.py)
df = con.sql("select * from mmm_input_market_weekly where market <> 'US'").df()
channels = ["spend_tv", "spend_online_video", "spend_paid_social", "spend_paid_search", "spend_affiliate"]
movable = channels[:3]
recent = df[df.week_start > df.week_start.max() - pd.Timedelta(weeks=13)]
now = recent.groupby("market")[channels].mean()
now_da = xr.DataArray(now.values, dims=("market", "channel"),
                      coords={"market": now.index, "channel": channels})
new_da = now_da.copy()
for r in pd.read_csv("analysis/05_budget_shift.csv").itertuples():
    new_da.loc[r.market, r.channel] = r.new_eur_week

# Part 3: budget slider, from 0% to 150% of the recommended shift: model forecast vs simulated truth
mmm = MMM.load("analysis/mmm_calibrated.nc")
mmm.add_original_scale_contribution_variable(var=["channel_contribution"])
planner = BudgetOptimizerWrapper(model=mmm, start_date="2026-12-07", end_date="2027-02-22")


def media_revenue(allocation):
    sims = planner.sample_response_distribution(allocation_strategy=allocation)
    contrib = sims["channel_contribution_original_scale"].sel(channel=movable)
    return contrib.sum(["date", "market", "channel"]).values


truth = json.load(open("data/ground_truth.json"))["markets"]


def true_weekly(market, channel, x):
    p = truth[market]["channels"][channel.replace("spend_", "")]
    return p["hill_beta_eur"] * x / (x + p["hill_half_saturation_eur"])


base = media_revenue(now_da)
steps = []
for f in np.round(np.arange(0, 1.51, 0.1), 1):
    alloc = now_da + f * (new_da - now_da)
    gain = media_revenue(alloc) - base
    low, high = np.percentile(gain, [3, 97])
    true_gain = 12 * sum(true_weekly(m, c, float(alloc.loc[m, c])) - true_weekly(m, c, float(now_da.loc[m, c]))
                         for m in now.index for c in movable)
    steps.append({"f": float(f), "model": round(float(gain.mean())), "lo": round(float(low)),
                  "hi": round(float(high)), "p": round(float((gain > 0).mean()), 3), "truth": round(true_gain)})
    print(f"{f:>4.0%}  model EUR {gain.mean():>9,.0f}   truth EUR {true_gain:>8,.0f}")

site = {
    "geo": geo,
    "now": {m: {c.replace("spend_", ""): round(float(now_da.loc[m, c])) for c in movable} for m in now.index},
    "new": {m: {c.replace("spend_", ""): round(float(new_da.loc[m, c])) for c in movable} for m in now.index},
    "slider": steps,
}
with open("docs/site_data.js", "w") as f:
    f.write("window.SITE = " + json.dumps(site) + ";\n")
print("Saved docs/site_data.js")
