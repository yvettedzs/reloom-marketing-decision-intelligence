"""Recommend budget shifts between TV, online video and paid social, using the calibrated MMM.

Each market keeps its own weekly budget for these three channels; only the mix changes.
Each channel may move at most 30% up or down. Search and affiliate are left out (not trusted yet).
"""
import warnings
import duckdb
import numpy as np
import pandas as pd
import xarray as xr
from pymc_marketing.mmm import MMM, BudgetOptimizerWrapper

warnings.filterwarnings("ignore")

# Part 1: current weekly spend = average of the last 13 weeks
con = duckdb.connect("dbt/reloom.duckdb", read_only=True)
df = con.sql("select * from mmm_input_market_weekly where market <> 'US'").df()
channels = ["spend_tv", "spend_online_video", "spend_paid_social", "spend_paid_search", "spend_affiliate"]
movable = channels[:3]
recent = df[df.week_start > df.week_start.max() - pd.Timedelta(weeks=13)]
now = recent.groupby("market")[channels].mean()
now_da = xr.DataArray(now.values, dims=("market", "channel"),
                      coords={"market": now.index, "channel": channels})

# Part 2: the fitted model and a 12-week planning window (Dec 2026 to Feb 2027)
mmm = MMM.load("analysis/mmm_calibrated.nc")
mmm.add_original_scale_contribution_variable(var=["channel_contribution"])
planner = BudgetOptimizerWrapper(model=mmm, start_date="2026-12-07", end_date="2027-02-22")

# Part 3: find the best mix in each market, one market at a time
new_da = now_da.copy()
for market in now.index:
    mask = xr.zeros_like(now_da, dtype=bool)
    mask.loc[market, movable] = True
    lower = xr.where(mask, now_da * 0.7, 0)
    upper = xr.where(mask, now_da * 1.3, 0)
    bounds = xr.concat([lower, upper], "bound").assign_coords(bound=["lower", "upper"])
    result = planner.optimize_budget(
        budget=float(now_da.where(mask).sum()),
        budget_bounds=bounds.transpose("market", "channel", "bound"),
        budgets_to_optimize=mask,
        x0=now_da.where(mask, 0),
        minimize_kwargs={"options": {"ftol": 0.01}},
    )
    new_da.loc[market, movable] = result.budgets.sel(market=market, channel=movable)
    print(f"{market} done")

table = (now_da.to_series().rename("now_eur_week").to_frame()
         .join(new_da.to_series().rename("new_eur_week")).reset_index())
table = table[table.channel.isin(movable)]
table["change_pct"] = (table.new_eur_week / table.now_eur_week - 1) * 100
print(table.round(0).to_string(index=False))
table.round(0).to_csv("analysis/05_budget_shift.csv", index=False)

# Part 4: how much more revenue the model expects over the 12 weeks, with uncertainty
def media_revenue(allocation):
    sims = planner.sample_response_distribution(allocation_strategy=allocation)
    contrib = sims["channel_contribution_original_scale"].sel(channel=movable)
    return contrib.sum(["date", "market", "channel"]).values

gain = media_revenue(new_da) - media_revenue(now_da)
low, high = np.percentile(gain, [3, 97])
print(f"Extra revenue over 12 weeks: EUR {gain.mean():,.0f} (94% range {low:,.0f} to {high:,.0f})")
print(f"Chance the shift pays off: {(gain > 0).mean():.0%}")
