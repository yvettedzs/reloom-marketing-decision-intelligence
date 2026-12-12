"""Reloom MMM as an MCP server: lets Claude answer what-if questions about the calibrated model.

Reads reloom_model.json (written by analysis/07_mcp_data.py), so it needs no PyMC and no .nc file.
All answers come from 500 posterior draws, so every number has a 94% HDI (highest density interval).
Run: python mcp_server/server.py   (Claude Code starts it for you via .mcp.json)
"""
import json
from pathlib import Path

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import minimize
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

D = json.loads((Path(__file__).parent / "reloom_model.json").read_text())
MARKETS, CHANNELS = D["markets"], D["channels"]
MOVABLE = ["tv", "online_video", "paid_social"]          # channels the model is trusted on
DEMAND_CHASING = ["paid_search", "affiliate"]           # budgets follow demand -> ROAS inflated
TESTED = {(g["market"], g["channel"]): g for g in D["geo_tests"]}
HDI = 0.94

server = MCPServer(
    "reloom-mmm",
    instructions=(
        "Tools for Reloom, a fictional European resale marketplace, built on a Bayesian marketing mix model "
        "calibrated with two geo tests. Markets: DE, FR, HU, IT, PL, UK. Channels: tv, online_video, "
        "paid_social, paid_search, affiliate. Money is EUR of net revenue. Always quote the 94% HDI and "
        "the trust level; paid_search and affiliate results are not reliable unless geo-tested."
    ),
)


# ---------- shared maths ----------

def _hdi(x):
    """Mean and 94% HDI (shortest interval holding 94% of the draws)."""
    x = np.sort(np.asarray(x, dtype=float))
    n = int(np.floor(HDI * len(x)))
    i = int(np.argmin(x[n:] - x[: len(x) - n]))
    return {"mean": round(float(x.mean()), 3), "low": round(float(x[i]), 3), "high": round(float(x[i + n]), 3)}


def _check(market=None, channel=None):
    if market is not None and market not in MARKETS:
        raise ToolError(f"Unknown market '{market}'. Use one of {MARKETS}.")
    if channel is not None and channel not in CHANNELS:
        raise ToolError(f"Unknown channel '{channel}'. Use one of {CHANNELS}.")


def weekly_revenue(market, channel, spend):
    """Weekly revenue (EUR) from a steady weekly spend, one value per posterior draw.

    Steady state: with normalised carryover, a constant spend x carries over to x, so only the
    logistic saturation matters: beta * (1 - e^(-lam*x/s)) / (1 + e^(-lam*x/s)) * target scale.
    """
    p = D["draws"][market][channel]
    z = np.asarray(p["lam"]) * spend / D["channel_scale"][channel]
    return np.asarray(p["beta"]) * (1 - np.exp(-z)) / (1 + np.exp(-z)) * D["target_scale"]


def _now(market, channel):
    return D["spend_now_eur_week"][market][channel]


def trust(market, channel):
    """Trust level with a one-line reason (rules explained in the README)."""
    if (market, channel) in TESTED:
        g = TESTED[(market, channel)]
        return "high", f"Geo-tested ({g['when']}, iROAS {g['iroas']}) and the model is calibrated to it."
    if channel in DEMAND_CHASING:
        return "low", ("Not geo-tested, and its budget follows demand, so the model credits it with sales "
                       "that would have happened anyway (endogeneity). Treat ROAS as an upper bound.")
    r = D["roas"][market][channel]
    if r["mean"] > 0 and (r["high"] - r["low"]) / r["mean"] > 1.5:
        return "low", "Not geo-tested and the 94% HDI is very wide (more than 1.5x the mean)."
    return "medium", "Not geo-tested, but spend is planned ahead (not demand-driven) and the HDI is reasonably narrow."


# ---------- the 9 tools ----------

@server.tool()
def get_model_health() -> dict:
    """Check whether the fitted model can be trusted at all: convergence (R-hat, effective sample size,
    divergences) and in-sample fit (R-squared, MAPE) per market. Call this before quoting other results."""
    h = D["health"]
    ok = h["max_r_hat"] <= 1.01 and h["min_ess_bulk"] >= 400 and h["divergences"] == 0
    return {**h, "passes_standard_checks": ok,
            "rules": "R-hat <= 1.01, bulk ESS >= 400, 0 divergences (Vehtari et al. 2021; Stan guidance).",
            "data_weeks": D["data_weeks"]}


@server.tool()
def get_channel_roi(market: str | None = None, channel: str | None = None) -> list[dict]:
    """Past average ROAS (EUR of net revenue per EUR spent) per market and channel over the 3 years of data,
    with 94% HDI, trust level and any geo test result. Use for judging past spend, not for the next euro
    (use get_marginal_roi for that). Leave market or channel empty for all."""
    _check(market, channel)
    rows = []
    for m in [market] if market else MARKETS:
        for c in [channel] if channel else CHANNELS:
            level, _ = trust(m, c)
            row = {"market": m, "channel": c, "roas": D["roas"][m][c], "trust": level}
            if (m, c) in TESTED:
                g = TESTED[(m, c)]
                row["geo_test_iroas"] = {"value": g["iroas"], "low_95": g["low_95"], "high_95": g["high_95"]}
            rows.append(row)
    return rows


@server.tool()
def get_marginal_roi(market: str, channel: str | None = None) -> list[dict]:
    """Return on the NEXT euro (marginal ROAS) at today's weekly spend, with 94% HDI, sorted best first.
    Compares it with the channel's average ROAS at that spend: a marginal ROAS far below the average
    means the channel is close to saturation. Best channel to put extra money into = highest marginal ROAS."""
    _check(market, channel)
    rows = []
    for c in [channel] if channel else CHANNELS:
        x = _now(market, channel=c)
        r0, r1 = weekly_revenue(market, c, x), weekly_revenue(market, c, x * 1.01)
        m_roas = (r1 - r0) / (0.01 * x)
        avg = r0 / x
        rows.append({"channel": c, "spend_now_eur_week": round(x), "marginal_roas": _hdi(m_roas),
                     "average_roas_at_this_spend": _hdi(avg),
                     "headroom": "room to grow" if np.mean(m_roas) > 0.5 * np.mean(avg) else "near saturation",
                     "trust": trust(market, c)[0]})
    return sorted(rows, key=lambda r: -r["marginal_roas"]["mean"])


@server.tool()
def get_contribution_breakdown(market: str | None = None) -> dict:
    """Share of net revenue (%) that each channel drove in the last 52 weeks, plus the baseline
    (revenue that would come without any media: brand, trend, season, promotions). 94% HDI."""
    _check(market)
    return {m: D["revenue_share_pct"][m] for m in ([market] if market else MARKETS)}


@server.tool()
def get_response_curve(market: str, channel: str) -> dict:
    """Diminishing returns and carryover for one channel in one market. Gives weekly revenue at 0% to 200%
    of today's weekly spend (94% HDI), how saturated the channel is now, and how long an ad keeps working
    (adstock retention alpha, half-life in weeks, share of the effect in the first week)."""
    _check(market, channel)
    x0 = _now(market, channel)
    beta_max = np.asarray(D["draws"][market][channel]["beta"]) * D["target_scale"]
    points = [{"pct_of_now": int(f * 100), "spend_eur_week": round(f * x0),
               "revenue_eur_week": _hdi(weekly_revenue(market, channel, f * x0))}
              for f in np.arange(0, 2.01, 0.25)]
    alpha = np.asarray(D["draws"][market][channel]["alpha"])
    w = alpha[:, None] ** np.arange(8)
    w = w / w.sum(axis=1, keepdims=True)
    return {"market": market, "channel": channel, "curve": points,
            "saturation_now_pct": _hdi(weekly_revenue(market, channel, x0) / beta_max * 100),
            "carryover": {"alpha": _hdi(alpha),
                          "half_life_weeks": _hdi(np.log(0.5) / np.log(np.clip(alpha, 1e-6, 0.999))),
                          "share_of_effect_in_week_1_pct": _hdi(w[:, 0] * 100),
                          "max_weeks": 8},
            "trust": trust(market, channel)[0],
            "note": "Steady-state curve: assumes the spend level is held for several weeks."}


class SpendChange(BaseModel):
    market: str = Field(description="DE, FR, HU, IT, PL or UK")
    channel: str = Field(description="tv, online_video, paid_social, paid_search or affiliate")
    change_eur_per_week: float = Field(description="Change in weekly spend, negative to cut")


def _gain(changes, weeks):
    gain = np.zeros(len(D["draws"][MARKETS[0]][CHANNELS[0]]["beta"]))
    for ch in changes:
        x0 = _now(ch.market, ch.channel)
        x1 = max(x0 + ch.change_eur_per_week, 0.0)
        gain += (weekly_revenue(ch.market, ch.channel, x1) - weekly_revenue(ch.market, ch.channel, x0)) * weeks
    return gain


@server.tool()
def simulate_budget_change(changes: list[SpendChange], weeks: int = 12) -> dict:
    """What-if: change weekly spend on one or more market/channel pairs and see the extra net revenue over
    `weeks` weeks (default 12), with 94% HDI and the chance the change pays off. Example: move EUR 2,000
    a week in DE from online_video to tv = two changes, -2000 and +2000."""
    for ch in changes:
        _check(ch.market, ch.channel)
    gain = _gain(changes, weeks)
    extra_spend = sum(max(_now(c.market, c.channel) + c.change_eur_per_week, 0) - _now(c.market, c.channel)
                      for c in changes) * weeks
    low_trust = sorted({f"{c.market} {c.channel}" for c in changes if trust(c.market, c.channel)[0] == "low"})
    return {"weeks": weeks, "extra_revenue_eur": _hdi(gain), "extra_spend_eur": round(extra_spend),
            "profit_after_spend_eur": _hdi(gain - extra_spend),
            "chance_revenue_goes_up": round(float((gain > 0).mean()), 3),
            "low_trust_channels_involved": low_trust,
            "note": "Steady-state forecast: ignores the few weeks carryover takes to build up."}


@server.tool()
def recommend_budget_mix(market: str | None = None, max_change_pct: float = 30) -> list[dict]:
    """Best split of each market's current TV + online_video + paid_social budget (total kept the same),
    with each channel moving at most max_change_pct up or down. Search and affiliate are left out on
    purpose: their ROAS is inflated until geo-tested. Returns the new weekly budgets and the 12-week gain."""
    _check(market)
    out = []
    for m in [market] if market else MARKETS:
        x0 = np.array([_now(m, c) for c in MOVABLE])
        k = max_change_pct / 100
        mean_rev = lambda x: -sum(weekly_revenue(m, c, xi).mean() for c, xi in zip(MOVABLE, x))
        res = minimize(mean_rev, x0, method="SLSQP", bounds=[(v * (1 - k), v * (1 + k)) for v in x0],
                       constraints=[{"type": "eq", "fun": lambda x: x.sum() - x0.sum()}],
                       options={"ftol": 1e-9})
        changes = [SpendChange(market=m, channel=c, change_eur_per_week=float(n - o))
                   for c, o, n in zip(MOVABLE, x0, res.x)]
        gain = _gain(changes, 12)
        out.append({"market": m,
                    "budgets": [{"channel": c, "now_eur_week": round(o), "new_eur_week": round(n),
                                 "change_pct": round((n / o - 1) * 100)} for c, o, n in zip(MOVABLE, x0, res.x)],
                    "extra_revenue_12_weeks_eur": _hdi(gain),
                    "chance_it_pays_off": round(float((gain > 0).mean()), 3)})
    return out


@server.tool()
def get_trust_level(market: str | None = None, channel: str | None = None) -> list[dict]:
    """How far to believe the model for each market and channel: high (geo-tested), medium (planned
    channels with a narrow HDI) or low (demand-chasing channels like search and affiliate, or very wide
    HDI), with the reason. Use before recommending any budget move."""
    _check(market, channel)
    return [{"market": m, "channel": c, "trust": trust(m, c)[0], "reason": trust(m, c)[1]}
            for m in ([market] if market else MARKETS) for c in ([channel] if channel else CHANNELS)]


@server.tool()
def suggest_next_test(top_n: int = 3) -> list[dict]:
    """Where the next geo test would teach the most: ranks untested market/channel pairs by weekly spend
    times the width of the ROAS 94% HDI (euros a week whose return we don't know), and suggests a design
    based on the DE search test (half the regions off for 6 weeks plus 2 weeks cooldown)."""
    rows = []
    for m in MARKETS:
        for c in CHANNELS:
            if (m, c) in TESTED:
                continue
            r = D["roas"][m][c]
            rows.append({"market": m, "channel": c, "spend_now_eur_week": round(_now(m, c)),
                         "roas_now": r, "eur_per_week_at_stake": round(_now(m, c) * (r["high"] - r["low"])),
                         "trust": trust(m, c)[0]})
    rows.sort(key=lambda r: -r["eur_per_week_at_stake"])
    for r in rows[:top_n]:
        r["suggested_design"] = ("Switch the channel off in half of the regions (matched on past revenue) "
                                 "for 6 weeks plus 2 weeks cooldown, then add the result to the model "
                                 "calibration as was done for DE paid search.")
    return rows[:top_n]


if __name__ == "__main__":
    server.run()
