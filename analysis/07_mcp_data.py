"""Write mcp_server/reloom_model.json: a small summary of the calibrated MMM for the MCP server (mcp_server/server.py).

The fitted model (analysis/mmm_calibrated.nc) is too big for GitHub, so this keeps only what the
server needs: 500 posterior draws of each channel's carryover and saturation, the scales, recent
spend, ROAS, revenue shares, fit checks and the geo test results.
Run from the project folder: python analysis/07_mcp_data.py  (about 1 minute)
"""
import json
import warnings

import arviz as az
import duckdb
import numpy as np
import pandas as pd
from pymc_marketing.mmm import MMM

warnings.filterwarnings("ignore")
HDI = 0.94


def summary(draws):
    """Mean and 94% HDI of a 1-D array of posterior draws."""
    x = np.sort(np.asarray(draws))
    n = int(np.floor(HDI * len(x)))
    i = int(np.argmin(x[n:] - x[:len(x) - n]))           # shortest window holding 94% of draws
    low, high = x[i], x[i + n]
    return {"mean": round(float(np.mean(draws)), 3), "low": round(float(low), 3), "high": round(float(high), 3)}


# Part 1: the fitted model and its data
mmm = MMM.load("analysis/mmm_calibrated.nc")
post = mmm.idata.posterior.to_dataset().stack(sample=("chain", "draw"))
const = mmm.idata.constant_data.to_dataset()
markets = [str(m) for m in const.market.values]
channels = [str(c) for c in const.channel.values]
short = {c: c.replace("spend_", "") for c in channels}
target_scale = float(const.target_scale)
channel_scale = {short[c]: float(const.channel_scale.sel(channel=c)) for c in channels}
dates = pd.to_datetime(const.date.values)
last52 = dates > dates.max() - pd.Timedelta(weeks=52)

# Part 2: model health (convergence and fit)
free = ["adstock_alpha", "saturation_lam", "saturation_beta", "gamma_control", "gamma_fourier",
        "intercept_contribution", "y_sigma"]
diag = az.summary(mmm.idata, var_names=free, kind="diagnostics")
mu = (mmm.idata.posterior["mu"].mean(("chain", "draw")) * target_scale).transpose("date", "market").values
obs = const.target_data.transpose("date", "market").values
fit = {}
for i, m in enumerate(markets):
    resid = obs[:, i] - mu[:, i]
    fit[m] = {"r2": round(float(1 - resid.var() / obs[:, i].var()), 3),
              "mape_pct": round(float(np.mean(np.abs(resid) / obs[:, i]) * 100), 1)}
health = {"n_parameters": int(len(diag)), "max_r_hat": round(float(diag.r_hat.max()), 3),
          "min_ess_bulk": int(diag.ess_bulk.min()),
          "divergences": int(mmm.idata.sample_stats.diverging.sum()),
          "chains": int(mmm.idata.posterior.sizes["chain"]), "draws_per_chain": int(mmm.idata.posterior.sizes["draw"]),
          "fit_by_market": fit}

# Part 3: ROAS (all 3 years) and revenue shares (last 52 weeks), per market and channel
contrib = post["channel_contribution"] * target_scale              # (date, market, channel, sample)
spend = const.channel_data                                         # (date, market, channel)
roas, shares = {}, {}
for m in markets:
    roas[m], shares[m] = {}, {}
    revenue_52 = float(const.target_data.sel(market=m)[last52].sum())
    for c in channels:
        cm = contrib.sel(market=m, channel=c)
        roas[m][short[c]] = summary(cm.sum("date").values / float(spend.sel(market=m, channel=c).sum()))
        shares[m][short[c]] = summary(cm[last52].sum("date").values / revenue_52 * 100)
    media = contrib.sel(market=m)[last52].sum(("date", "channel")).values / revenue_52 * 100
    shares[m]["all_media"] = summary(media)
    shares[m]["baseline"] = summary(100 - media)

# Part 4: 500 posterior draws of carryover and saturation, for curves and what-ifs
rng = np.random.default_rng(20261202)
pick = np.sort(rng.choice(post.sizes["sample"], 500, replace=False))
draws = {m: {short[c]: {p: np.round(post[f"{v}"].sel(market=m, channel=c).values[pick], 6).tolist()
                        for p, v in [("alpha", "adstock_alpha"), ("lam", "saturation_lam"), ("beta", "saturation_beta")]}
             for c in channels} for m in markets}

# Part 5: current weekly spend = average of the last 13 weeks (same as 05_budget_shift.py)
con = duckdb.connect("dbt/reloom.duckdb", read_only=True)
df = con.sql("select * from mmm_input_market_weekly where market <> 'US'").df()
recent = df[df.week_start > df.week_start.max() - pd.Timedelta(weeks=13)]
now = recent.groupby("market")[channels].mean()
spend_now = {m: {short[c]: round(float(now.loc[m, c]), 2) for c in channels} for m in markets}

out = {
    "about": "Reloom calibrated Bayesian MMM (pymc-marketing 1.5.0), fictional data. Money in EUR, net revenue.",
    "markets": markets, "channels": [short[c] for c in channels],
    "data_weeks": [str(dates.min().date()), str(dates.max().date())],
    "interval": "94% HDI",
    "target_scale": target_scale, "channel_scale": channel_scale,
    "health": health, "roas": roas, "revenue_share_pct": shares,
    "spend_now_eur_week": spend_now, "draws": draws,
    "geo_tests": [
        {"market": "DE", "channel": "paid_search", "when": "7 Sep 2026, 6 weeks + 2 cooldown",
         "iroas": 0.60, "low_95": 0.20, "high_95": 1.02},
        {"market": "FR", "channel": "tv", "when": "4 May 2026, 8 weeks + 4 cooldown",
         "iroas": 1.09, "low_95": 1.01, "high_95": 1.17},
    ],
}
with open("mcp_server/reloom_model.json", "w") as f:
    json.dump(out, f)
print(f"Saved mcp_server/reloom_model.json: {health['n_parameters']} parameters, worst R-hat {health['max_r_hat']}, "
      f"smallest ESS {health['min_ess_bulk']}, {health['divergences']} divergences")
