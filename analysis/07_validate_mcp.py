"""Check each MCP tool against the simulator's planted truth (data/ground_truth.json).

The server never sees the truth (nobody has it in real life). This script is the honest scorecard.
Run from the project folder: python analysis/07_validate_mcp.py   (a few seconds)
Writes analysis/07_mcp_validation.md.
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "mcp_server")
import server as s  # noqa: E402

truth = json.load(open("data/ground_truth.json"))["markets"]
T = lambda m, c: truth[m]["channels"][c]
true_weekly = lambda m, c, x: T(m, c)["hill_beta_eur"] * x / (x + T(m, c)["hill_half_saturation_eur"])
results = []


def check(n, tool, test, passed, detail):
    results.append({"#": n, "tool": tool, "check": test, "result": "PASS" if passed else "FAIL", "detail": detail})


# 1 model health: standard convergence rules
h = s.get_model_health()
check(1, "get_model_health", "R-hat <= 1.01, ESS >= 400, 0 divergences", h["passes_standard_checks"],
      f"R-hat {h['max_r_hat']}, ESS {h['min_ess_bulk']}, {h['divergences']} divergences")

# 2 channel ROI: geo test and truth, trusted channels only (TV, video, social)
roi = pd.DataFrame(s.get_channel_roi())
roi["truth"] = [T(m, c)["roas_own_market"] for m, c in zip(roi.market, roi.channel)]
roi["mean"] = roi.roas.str["mean"]
roi["inside"] = [r["low"] <= t <= r["high"] for r, t in zip(roi.roas, roi.truth)]
de = roi[(roi.market == "DE") & (roi.channel == "paid_search")].iloc[0]
check(2, "get_channel_roi", "DE search inside geo-test range 0.20-1.02", 0.20 <= de["mean"] <= 1.02,
      f"model {de['mean']:.2f}, geo 0.60, truth {de.truth:.2f}")
planned = roi[roi.channel.isin(s.MOVABLE)]
check(2, "get_channel_roi", "Truth inside 94% HDI for >= 75% of TV/video/social", planned.inside.mean() >= 0.75,
      f"{planned.inside.sum()} of {len(planned)} ({planned.inside.mean():.0%})")

# 3 marginal ROI: does the model rank TV/video/social like the truth, at today's spend?
hits, n = 0, 0
for m in s.MARKETS:
    rows = [r for r in s.get_marginal_roi(m) if r["channel"] in s.MOVABLE]
    model_worst = min(rows, key=lambda r: r["marginal_roas"]["mean"])["channel"]
    t_m = {c: (true_weekly(m, c, 1.01 * s._now(m, c)) - true_weekly(m, c, s._now(m, c))) / (0.01 * s._now(m, c))
           for c in s.MOVABLE}
    hits += model_worst == min(t_m, key=t_m.get)
    n += 1
check(3, "get_marginal_roi", "Worst channel for the next euro matches truth in >= 4 of 6 markets", hits >= 4,
      f"{hits} of {n} markets")

# 4 contribution shares: media share of revenue vs truth (truth ROAS x spend), last 52 weeks
import duckdb  # noqa: E402
df = duckdb.connect("dbt/reloom.duckdb", read_only=True).sql(
    "select * from mmm_input_market_weekly where market <> 'US'").df()
last = df[df.week_start > df.week_start.max() - pd.Timedelta(weeks=52)]
inside, ch_in, ch_n, model_avg, true_avg = 0, 0, 0, 0, 0
for m in s.MARKETS:
    g = last[last.market == m]
    t_c = {c: T(m, c)["roas_own_market"] * g[f"spend_{c}"].sum() / g.net_revenue_eur.sum() * 100 for c in s.CHANNELS}
    b = s.get_contribution_breakdown(m)[m]
    inside += b["all_media"]["low"] <= sum(t_c.values()) <= b["all_media"]["high"]
    model_avg += b["all_media"]["mean"] / 6
    true_avg += sum(t_c.values()) / 6
    for c in s.MOVABLE:
        ch_in += b[c]["low"] <= t_c[c] <= b[c]["high"]
        ch_n += 1
check(4, "get_contribution_breakdown", "True media share inside 94% HDI in >= 4 of 6 markets", inside >= 4,
      f"{inside} of 6 markets (model {model_avg:.0f}% vs truth {true_avg:.0f}% on average: search and affiliate inflated)")
check(4, "get_contribution_breakdown", "True TV/video/social share inside 94% HDI for >= 75%", ch_in / ch_n >= 0.75,
      f"{ch_in} of {ch_n}")

# 5 response curve: carryover alpha vs truth, TV/video/social
a_in, a_n = 0, 0
for m in s.MARKETS:
    for c in s.MOVABLE:
        a = s.get_response_curve(m, c)["carryover"]["alpha"]
        a_in += a["low"] <= T(m, c)["alpha"] <= a["high"]
        a_n += 1
check(5, "get_response_curve", "True carryover inside 94% HDI for >= 75% of TV/video/social", a_in / a_n >= 0.75,
      f"{a_in} of {a_n}")

# 6 simulate: the README's budget shift, model vs truth
shift = pd.read_csv("analysis/05_budget_shift.csv")
changes = [s.SpendChange(market=r.market, channel=r.channel.replace("spend_", ""),
                         change_eur_per_week=r.new_eur_week - r.now_eur_week) for r in shift.itertuples()]
sim = s.simulate_budget_change(changes)
t_gain = 12 * sum(true_weekly(c.market, c.channel, s._now(c.market, c.channel) + c.change_eur_per_week)
                  - true_weekly(c.market, c.channel, s._now(c.market, c.channel)) for c in changes)
g = sim["extra_revenue_eur"]
check(6, "simulate_budget_change", "True gain is positive and inside the 94% HDI", t_gain > 0 and g["low"] <= t_gain <= g["high"],
      f"model EUR {g['mean']:,.0f} ({g['low']:,.0f} to {g['high']:,.0f}), truth EUR {t_gain:,.0f}")

# 7 recommend: same direction as 05_budget_shift.py, and the shift really pays off in truth
rec = s.recommend_budget_mix()
same, n = 0, 0
rec_changes = []
for r in rec:
    for b in r["budgets"]:
        old = shift[(shift.market == r["market"]) & (shift.channel == f"spend_{b['channel']}")].change_pct.iloc[0]
        same += np.sign(round(b["change_pct"] / 5)) == np.sign(round(old / 5))
        n += 1
        rec_changes.append((r["market"], b["channel"], b["new_eur_week"] - b["now_eur_week"]))
t_rec = 12 * sum(true_weekly(m, c, s._now(m, c) + d) - true_weekly(m, c, s._now(m, c)) for m, c, d in rec_changes)
check(7, "recommend_budget_mix", "Same direction as 05_budget_shift.py for >= 14 of 18 moves", same >= 14, f"{same} of {n}")
check(7, "recommend_budget_mix", "Recommended mix gains revenue in truth", t_rec > 0, f"truth EUR {t_rec:,.0f} over 12 weeks")

# 8 trust: errors vs truth should grow from high to medium to low
roi["trust"] = [s.trust(m, c)[0] for m, c in zip(roi.market, roi.channel)]
roi["abs_error"] = (roi["mean"] - roi.truth).abs()
err = roi.groupby("trust").abs_error.mean()
check(8, "get_trust_level", "Average ROAS error: high < medium < low", err["high"] < err["medium"] < err["low"],
      ", ".join(f"{k} {v:.2f}" for k, v in err[["high", "medium", "low"]].items()))

# 9 next test: the top suggestion should be a channel the model gets badly wrong
top = s.suggest_next_test(1)[0]
top_err = roi[(roi.market == top["market"]) & (roi.channel == top["channel"])].abs_error.iloc[0]
check(9, "suggest_next_test", "Top pick has a ROAS error above the median", top_err > roi.abs_error.median(),
      f"{top['market']} {top['channel']}: error {top_err:.2f} vs median {roi.abs_error.median():.2f}")

out = pd.DataFrame(results)
print(out.to_string(index=False))
print(f"\n{(out.result == 'PASS').sum()} of {len(out)} checks pass")
with open("analysis/07_mcp_validation.md", "w") as f:
    f.write("# MCP tools checked against the planted truth\n\n")
    f.write("| # | Tool | Check | Result | Detail |\n|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['#']} | `{r['tool']}` | {r['check']} | {r['result']} | {r['detail']} |\n")
    f.write(f"\n{(out.result == 'PASS').sum()} of {len(out)} checks pass.\n")
