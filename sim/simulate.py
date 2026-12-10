"""Simulate Reloom, a fictional second-hand marketplace. All data written here is synthetic.

Implements the approved "Data design spec" (2 December 2026). Every true value is written
to data/ground_truth.json so the models can be scored against it later.

Outputs (data/raw/):
  markets.csv                    market, pool, launch_date, revenue_share_of_gmv
  daily_media_spend.csv          date, market, channel, spend_eur, impressions, platform_attributed_revenue_eur
  daily_kpis.csv                 date, market, category, orders, gmv_eur, net_revenue_eur, new_buyers
  daily_promotions.csv           date, market, free_shipping_promo
  geo_test_de_search_daily.csv   date, region_id, test_group, net_revenue_eur, spend_eur
  geo_test_fr_tv_daily.csv       date, region_id, test_group, net_revenue_eur, spend_eur
Plus data/ground_truth.json.
All money is in euros (UK and US amounts converted at a fixed rate, for simplicity).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261202
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

START = pd.Timestamp("2023-12-04")  # Monday
N_WEEKS = 156                        # to 29 November 2026
WEEKS = pd.date_range(START, periods=N_WEEKS, freq="7D")
US_LAUNCH = pd.Timestamp("2026-01-05")

# --- Frame (spec section 1) ---
ANNUAL_REVENUE_2026 = 110e6          # net revenue, last 52 weeks [assumption: 1/10 of a large European resale marketplace]
ORGANIC_GROWTH = 1.30                # a year [sourced: large European resale marketplace +36% 2024, +38% 2025]
MEDIA_SHARE_OF_REVENUE = 0.15        # [assumption]
NOISE_SD = 0.025

# --- Markets and pools (spec section 2); shares of 2026 net revenue ---
MARKETS = {
    "FR": dict(pool="Western Europe", share=0.30),
    "DE": dict(pool="Western Europe", share=0.17),
    "IT": dict(pool="Western Europe", share=0.13),
    "PL": dict(pool="Central/Nordic/Baltic", share=0.13),
    "HU": dict(pool="Central/Nordic/Baltic", share=0.02),
    "UK": dict(pool="UK-US-AU", share=0.24),
    "US": dict(pool="UK-US-AU", share=0.01),
}
REVENUE_SHARE_OF_GMV = {m: 0.10 for m in MARKETS} | {"US": 0.07}  # US: no seller fees [sourced]

# --- Channels (spec section 3) ---
#   budget: share of media budget; alpha: weekly carryover; k: half-saturation spend / average spend
#   (smaller k = stronger diminishing returns); roas: true average ROAS including spillover
CHANNELS = {
    "tv":           dict(budget=0.30, alpha=0.60, k=1.0, roas=1.4),
    "online_video": dict(budget=0.15, alpha=0.25, k=1.5, roas=1.0),
    "paid_social":  dict(budget=0.30, alpha=0.15, k=1.5, roas=2.0),
    "paid_search":  dict(budget=0.15, alpha=0.05, k=0.8, roas=0.8),
    "affiliate":    dict(budget=0.10, alpha=0.10, k=3.0, roas=1.1),
}
L_MAX = 8
SPILLOVER = {"tv": 0.15, "online_video": 0.15, "paid_social": 0.15, "paid_search": 0.0, "affiliate": 0.0}
US_EFFECTIVENESS = 0.60              # vs UK [assumption]
# Platform-reported (last-click style) revenue as a multiple of true incremental revenue [assumption;
# the Google geo paper shows platform figures overstating search by at least 20%]
PLATFORM_MULTIPLE = {"tv": 0.0, "online_video": 0.3, "paid_social": 0.8, "paid_search": 3.0, "affiliate": 2.0}
CPM = {"tv": 9.0, "online_video": 7.5, "paid_social": 5.0, "paid_search": 22.0, "affiliate": 14.0}

# --- Categories (spec section 6) ---
CATEGORIES = ["fashion", "kids", "home", "electronics"]
CAT_SHARE_START = np.array([0.72, 0.14, 0.08, 0.06])
CAT_SHARE_END = np.array([0.64, 0.14, 0.11, 0.11])
CHANNEL_CAT_MIX = {
    "tv":           np.array([0.80, 0.12, 0.05, 0.03]),
    "online_video": np.array([0.60, 0.12, 0.12, 0.16]),
    "paid_social":  np.array([0.55, 0.15, 0.18, 0.12]),
    "paid_search":  np.array([0.45, 0.10, 0.17, 0.28]),
    "affiliate":    np.array([0.45, 0.10, 0.18, 0.27]),
}
UK_US_BLOCKED = np.array([0, 0, 1, 1], dtype=bool)  # home (mostly over 2 kg) and electronics can't cross UK-US
AOV = {"fashion": 21.0, "kids": 14.0, "home": 28.0, "electronics": 85.0}

PROMO_RATE, PROMO_LIFT = 0.10, 0.07

# --- Geo tests (spec section 8) ---
GEO_TESTS = {
    "de_search": dict(market="DE", channel="paid_search", n_regions=40, start="2026-09-07", weeks=6, cooldown=2, history=52),
    "fr_tv":     dict(market="FR", channel="tv",          n_regions=60, start="2026-05-04", weeks=8, cooldown=4, history=52),
}


def adstock(x, alpha, l_max=L_MAX):
    """Normalised geometric adstock (weights sum to 1)."""
    w = alpha ** np.arange(l_max)
    w /= w.sum()
    out = np.zeros(len(x))
    for lag in range(l_max):
        out[lag:] += w[lag] * x[: len(x) - lag]
    return out


def hill(x, beta, half):
    """Hill curve with slope 1 (Meridian's default shape): beta * x / (x + half)."""
    return beta * x / (x + half)


def season_index(weeks):
    doy = weeks.dayofyear.values
    # spring clear-out and autumn wardrobe change peaks, December dip
    return np.exp(0.09 * np.sin(2 * np.pi * (doy - 60) / 365.25) + 0.06 * np.sin(4 * np.pi * (doy - 20) / 365.25)
                  - 0.06 * np.exp(-((doy - 358) % 365) / 6.0))


def flighting(rng, n, on_min=3, on_max=7, off_min=3, off_max=8):
    on = np.zeros(n)
    i = int(rng.integers(0, 4))
    while i < n:
        length = int(rng.integers(on_min, on_max))
        on[i:i + length] = 1
        i += length + int(rng.integers(off_min, off_max))
    return on


def assign_regions(rng, n):
    """Size-ranked pairs, one of each pair treated at random (Google geo paper)."""
    weights = rng.dirichlet(np.full(n, 8.0))
    treated = np.zeros(n, dtype=bool)
    order = np.argsort(weights)
    for i in range(0, n, 2):
        treated[rng.choice(order[i:i + 2])] = True
    return weights, treated


def main():
    rng = np.random.default_rng(SEED)
    RAW.mkdir(parents=True, exist_ok=True)
    t = np.arange(N_WEEKS)
    season = season_index(WEEKS)
    live = {m: (WEEKS >= US_LAUNCH) if m == "US" else np.ones(N_WEEKS, dtype=bool) for m in MARKETS}

    # Revenue path each market is planned around (end level set by the 2026 target)
    weekly_end = ANNUAL_REVENUE_2026 / 52
    plan = {}
    for m, cfg in MARKETS.items():
        if m == "US":
            ramp = np.clip((WEEKS - US_LAUNCH).days.values / 7, 0, None)
            plan[m] = np.where(live[m], weekly_end * cfg["share"] * (1 + ramp / 10), 0.0)   # about 5x by week 47
        else:
            plan[m] = weekly_end * cfg["share"] * ORGANIC_GROWTH ** ((t - (N_WEEKS - 1)) / 52)

    # Unobserved demand shocks per market (search and affiliate budgets chase these)
    shock = {}
    for m in MARKETS:
        s = np.zeros(N_WEEKS)
        for i in range(1, N_WEEKS):
            s[i] = 0.75 * s[i - 1] + rng.normal(0, 0.035)
        shock[m] = s

    # ---------------- Spend ----------------
    spend = {m: {} for m in MARKETS}
    test_windows = {}
    for key, g in GEO_TESTS.items():
        s = pd.Timestamp(g["start"])
        test_windows[key] = (WEEKS >= s) & (WEEKS < s + pd.Timedelta(weeks=g["weeks"]))
    for m in MARKETS:
        budget = MEDIA_SHARE_OF_REVENUE * plan[m]
        if m == "US":  # front-loaded launch budget
            wk = np.clip((WEEKS - US_LAUNCH).days.values / 7, 0, None)
            budget = np.where(live[m], weekly_end * 0.05 * np.exp(-wk / 20) + MEDIA_SHARE_OF_REVENUE * plan[m], 0.0)
        tv_on = flighting(rng, N_WEEKS)
        if m == "FR":  # TV must be on before and during the French TV test
            s = pd.Timestamp(GEO_TESTS["fr_tv"]["start"])
            tv_on[(WEEKS >= s - pd.Timedelta(weeks=4)) & (WEEKS < s + pd.Timedelta(weeks=12))] = 1
        tv_scale = 1 / max(tv_on.mean(), 0.3)
        quarter_cap = np.repeat(rng.lognormal(0, 0.18, N_WEEKS // 13 + 1), 13)[:N_WEEKS]
        search_driver = np.exp(0.8 * np.log(season) + 1.5 * shock[m])
        aff_driver = np.exp(0.6 * np.log(season) + 0.8 * shock[m])
        social_wave = 1 + 0.35 * np.sin(2 * np.pi * t / 26 + rng.uniform(0, 6))
        spend[m]["tv"] = budget * CHANNELS["tv"]["budget"] * tv_on * tv_scale * rng.lognormal(0, 0.2, N_WEEKS)
        spend[m]["online_video"] = budget * CHANNELS["online_video"]["budget"] * rng.lognormal(0, 0.35, N_WEEKS)
        spend[m]["paid_social"] = budget * CHANNELS["paid_social"]["budget"] * social_wave * rng.lognormal(0, 0.2, N_WEEKS)
        spend[m]["paid_search"] = budget * CHANNELS["paid_search"]["budget"] * search_driver / search_driver.mean() * quarter_cap * rng.lognormal(0, 0.10, N_WEEKS)
        spend[m]["affiliate"] = budget * CHANNELS["affiliate"]["budget"] * aff_driver / aff_driver.mean() * rng.lognormal(0, 0.25, N_WEEKS)
        for c in CHANNELS:
            spend[m][c] = np.where(live[m], spend[m][c], 0.0)

    # ---------------- True response curves ----------------
    params = {m: {} for m in MARKETS}
    for m in MARKETS:
        for c, cfg in CHANNELS.items():
            x = spend[m][c][live[m]]
            avg = x[x > 0].mean() if (x > 0).any() else 1.0
            half = cfg["k"] * avg
            roas = cfg["roas"] * float(np.exp(rng.normal(0, 0.15)))  # +/-15% by market
            if m == "US":
                roas = cfg["roas"] * US_EFFECTIVENESS
            beta = roas * avg * (1 + cfg["k"])  # so that hill(avg)/avg = roas
            params[m][c] = dict(alpha=cfg["alpha"], half=half, beta=beta, design_roas=roas, avg_weekly_spend=avg)

    # Geo test regions
    regions = {}
    for key, g in GEO_TESTS.items():
        w, tr = assign_regions(rng, g["n_regions"])
        regions[key] = dict(weights=w, treated=tr, w_treated=float(w[tr].sum()))

    # Total effect of each channel in each market (before spillover split); geo tests handled by group
    effect = {m: {} for m in MARKETS}
    geo_parts = {}
    for m in MARKETS:
        for c in CHANNELS:
            p = params[m][c]
            test_key = next((k for k, g in GEO_TESTS.items() if g["market"] == m and g["channel"] == c), None)
            if test_key:
                win = test_windows[test_key]
                wt = regions[test_key]["w_treated"]
                x_full = spend[m][c].copy()
                x_ctrl = x_full * (1 - wt)
                x_trt = np.where(win, 0.0, x_full * wt)
                e_ctrl = (1 - wt) * hill(adstock(x_ctrl / (1 - wt), p["alpha"]), p["beta"], p["half"])
                e_trt = wt * hill(adstock(x_trt / wt, p["alpha"]), p["beta"], p["half"])
                e_trt_cf = wt * hill(adstock(x_full, p["alpha"]), p["beta"], p["half"])  # had treated kept spending
                effect[m][c] = e_ctrl + e_trt
                spend[m][c] = x_ctrl + x_trt
                geo_parts[test_key] = dict(e_ctrl=e_ctrl, e_trt=e_trt, e_trt_cf=e_trt_cf, x_ctrl=x_ctrl, x_trt=x_trt, x_full=x_full)
            else:
                effect[m][c] = hill(adstock(spend[m][c], p["alpha"]), p["beta"], p["half"])

    # Spillover: a share of TV, video and social effect lands in other markets of the same pool
    received = {m: {c: np.zeros((N_WEEKS, 4)) for c in CHANNELS} for m in MARKETS}   # by category
    own = {m: {c: np.zeros((N_WEEKS, 4)) for c in CHANNELS} for m in MARKETS}
    spill_lost = {m: {c: np.zeros(N_WEEKS) for c in CHANNELS} for m in MARKETS}
    for m, cfg in MARKETS.items():
        others = [o for o, oc in MARKETS.items() if oc["pool"] == cfg["pool"] and o != m]
        for c in CHANNELS:
            mix = CHANNEL_CAT_MIX[c]
            e = effect[m][c]
            sp = SPILLOVER[c] if others else 0.0
            own[m][c] = (1 - sp) * e[:, None] * mix[None, :]
            if sp == 0:
                continue
            w_others = np.array([MARKETS[o]["share"] for o in others])
            for o, wo in zip(others, w_others / w_others.sum()):
                part = sp * wo * e[:, None] * mix[None, :]
                part = part * live[o][:, None]
                if {m, o} == {"UK", "US"}:
                    spill_lost[m][c] += part[:, UK_US_BLOCKED].sum(axis=1)
                    part[:, UK_US_BLOCKED] = 0.0
                received[o][c] += part

    # ---------------- Revenue ----------------
    rows_kpi, rows_promo, revenue_total, baseline_store = [], [], {}, {}
    frac = t / (N_WEEKS - 1)
    base_share = CAT_SHARE_START[None, :] * (1 - frac[:, None]) + CAT_SHARE_END[None, :] * frac[:, None]
    for m in MARKETS:
        promo = ((rng.random(N_WEEKS) < PROMO_RATE) & live[m]).astype(int)
        media = sum(own[m][c].sum(axis=1) + received[m][c].sum(axis=1) for c in CHANNELS)
        organic_share = 1 - MEDIA_SHARE_OF_REVENUE * 1.4
        baseline = organic_share * plan[m] * season * np.exp(shock[m]) * (1 + PROMO_LIFT * promo)
        noise = rng.normal(0, NOISE_SD, N_WEEKS) * plan[m]
        baseline = np.where(live[m], baseline + noise, 0.0)
        cat = baseline[:, None] * base_share + sum(own[m][c] + received[m][c] for c in CHANNELS)
        cat = np.clip(cat, 0, None)
        revenue_total[m] = cat.sum(axis=1)
        baseline_store[m] = baseline
        for w in range(N_WEEKS):
            if not live[m][w]:
                continue
            for k, cg in enumerate(CATEGORIES):
                rows_kpi.append((WEEKS[w], m, cg, cat[w, k]))
            rows_promo.append((WEEKS[w], m, promo[w]))

    # ---------------- Write daily files (weekly totals preserved) ----------------
    dow_spend = np.array([0.15, 0.15, 0.14, 0.14, 0.14, 0.14, 0.14])
    dow_rev = np.array([0.15, 0.14, 0.13, 0.13, 0.13, 0.15, 0.17])

    pd.DataFrame([(m, c["pool"], str(US_LAUNCH.date()) if m == "US" else str(START.date()), REVENUE_SHARE_OF_GMV[m])
                  for m, c in MARKETS.items()], columns=["market", "pool", "launch_date", "revenue_share_of_gmv"]
                 ).to_csv(RAW / "markets.csv", index=False)

    rows = []
    for m in MARKETS:
        for c in CHANNELS:
            platform = PLATFORM_MULTIPLE[c] * effect[m][c] * rng.lognormal(0, 0.1, N_WEEKS)
            for w in range(N_WEEKS):
                if live[m][w]:
                    rows.append((WEEKS[w], m, c, spend[m][c][w], platform[w]))
    sp = pd.DataFrame(rows, columns=["week", "market", "channel", "spend", "platform"])
    daily = []
    for d in range(7):
        x = sp.copy()
        x["date"] = x["week"] + pd.Timedelta(days=d)
        x["spend_eur"] = (x["spend"] * dow_spend[d]).round(2)
        x["impressions"] = (x["spend_eur"] / x["channel"].map(CPM) * 1000 * rng.lognormal(0, 0.05, len(x))).round().astype(int)
        x["platform_attributed_revenue_eur"] = (x["platform"] * dow_rev[d]).round(2)
        daily.append(x)
    pd.concat(daily)[["date", "market", "channel", "spend_eur", "impressions", "platform_attributed_revenue_eur"]] \
        .sort_values(["date", "market", "channel"]).to_csv(RAW / "daily_media_spend.csv", index=False, date_format="%Y-%m-%d")

    kp = pd.DataFrame(rows_kpi, columns=["week", "market", "category", "rev"])
    daily = []
    for d in range(7):
        x = kp.copy()
        x["date"] = x["week"] + pd.Timedelta(days=d)
        x["net_revenue_eur"] = (x["rev"] * dow_rev[d]).round(2)
        x["gmv_eur"] = (x["net_revenue_eur"] / x["market"].map(REVENUE_SHARE_OF_GMV) * rng.lognormal(0, 0.01, len(x))).round(2)
        x["orders"] = (x["gmv_eur"] / x["category"].map(AOV)).round().astype(int)
        x["new_buyers"] = (x["orders"] * np.where(x["market"] == "US", 0.25, 0.06) * rng.lognormal(0, 0.05, len(x))).round().astype(int)
        daily.append(x)
    pd.concat(daily)[["date", "market", "category", "orders", "gmv_eur", "net_revenue_eur", "new_buyers"]] \
        .sort_values(["date", "market", "category"]).to_csv(RAW / "daily_kpis.csv", index=False, date_format="%Y-%m-%d")

    pr = pd.DataFrame(rows_promo, columns=["week", "market", "free_shipping_promo"])
    pd.concat([pr.assign(date=pr.week + pd.Timedelta(days=d)) for d in range(7)])[["date", "market", "free_shipping_promo"]] \
        .sort_values(["date", "market"]).to_csv(RAW / "daily_promotions.csv", index=False, date_format="%Y-%m-%d")

    # ---------------- Geo test regional panels ----------------
    geo_truth = {}
    for key, g in GEO_TESTS.items():
        m, c = g["market"], g["channel"]
        start = pd.Timestamp(g["start"])
        first = start - pd.Timedelta(weeks=g["history"])
        last = start + pd.Timedelta(weeks=g["weeks"] + g["cooldown"])
        idx = np.where((WEEKS >= first) & (WEEKS < last))[0]
        reg = regions[key]
        gp = geo_parts[key]
        wt = reg["w_treated"]
        rest = revenue_total[m] - (own[m][c].sum(axis=1))   # everything except this channel's own effect in m
        r_noise = rng.normal(0, 0.03, (g["n_regions"], len(idx)))
        r_bias = rng.normal(0, 0.03, g["n_regions"])
        rows = []
        for r in range(g["n_regions"]):
            grp_w = wt if reg["treated"][r] else 1 - wt
            for j, w in enumerate(idx):
                e = (gp["e_trt"][w] if reg["treated"][r] else gp["e_ctrl"][w]) * (1 - SPILLOVER[c]) * reg["weights"][r] / grp_w
                x = (gp["x_trt"][w] if reg["treated"][r] else gp["x_ctrl"][w]) * reg["weights"][r] / grp_w
                rev = rest[w] * reg["weights"][r] * (1 + r_bias[r]) * (1 + r_noise[r, j]) + e
                for d in range(7):
                    rows.append((WEEKS[w] + pd.Timedelta(days=d), f"{m}-R{r + 1:02d}",
                                 "treatment" if reg["treated"][r] else "control", round(rev * dow_rev[d], 2), round(x * dow_spend[d], 2)))
        pd.DataFrame(rows, columns=["date", "region_id", "test_group", "net_revenue_eur", "spend_eur"]).to_csv(
            RAW / f"geo_test_{key}_daily.csv", index=False, date_format="%Y-%m-%d")
        win = test_windows[key]
        post = (WEEKS >= start) & (WEEKS < last)
        own_lift = (gp["e_trt"] - gp["e_trt_cf"]) * (1 - SPILLOVER[c])
        geo_truth[key] = dict(market=m, channel=c, start=g["start"], test_weeks=g["weeks"], cooldown_weeks=g["cooldown"],
                              n_regions=g["n_regions"], treated_revenue_weight=wt,
                              true_weekly_lift_in_test_market_eur=float(own_lift[win].mean()),
                              true_total_lift_test_plus_cooldown_eur=float(own_lift[post].sum()),
                              weekly_spend_withheld_eur=float((gp["x_full"] * wt)[win].mean()),
                              true_iroas_in_test_market_incl_cooldown=float(-own_lift[post].sum() / (gp["x_full"] * wt)[win].sum()))

    # ---------------- Ground truth ----------------
    gt = {"note": "Synthetic ground truth for Reloom, a fictional marketplace. Not real data.",
          "spec": "Data design spec, approved 2 December 2026", "weeks": [str(w.date()) for w in WEEKS],
          "us_launch": str(US_LAUNCH.date()), "spillover_share": SPILLOVER, "us_effectiveness_vs_uk": US_EFFECTIVENESS,
          "platform_multiple": PLATFORM_MULTIPLE, "geo_tests": geo_truth,
          "channels": {c: dict(alpha=v["alpha"], k=v["k"], design_roas=v["roas"], category_mix=dict(zip(CATEGORIES, CHANNEL_CAT_MIX[c].tolist())))
                       for c, v in CHANNELS.items()}, "markets": {}}
    for m in MARKETS:
        gt["markets"][m] = {"pool": MARKETS[m]["pool"], "channels": {}}
        for c in CHANNELS:
            p = params[m][c]
            s_tot = float(spend[m][c].sum())
            if s_tot == 0:
                continue
            total = float(effect[m][c].sum())
            own_total = float(own[m][c].sum())
            x0 = p["avg_weekly_spend"]
            mroas = float((hill(x0 * 1.01, p["beta"], p["half"]) - hill(x0, p["beta"], p["half"])) / (0.01 * x0))
            gt["markets"][m]["channels"][c] = dict(
                alpha=p["alpha"], hill_half_saturation_eur=p["half"], hill_beta_eur=p["beta"], total_spend_eur=s_tot,
                roas_total=total / s_tot, roas_own_market=own_total / s_tot,
                roas_spillover_received_elsewhere=(total - own_total - float(spill_lost[m][c].sum())) / s_tot,
                spillover_lost_to_shipping_eur=float(spill_lost[m][c].sum()),
                marginal_roas_at_avg_spend=mroas, avg_weekly_spend_eur=x0)
        gt["markets"][m]["media_share_of_revenue"] = float(sum(own[m][c].sum() + received[m][c].sum() for c in CHANNELS) / revenue_total[m].sum())
        gt["markets"][m]["spend_share_of_revenue"] = float(sum(spend[m][c].sum() for c in CHANNELS) / revenue_total[m].sum())
    (ROOT / "data" / "ground_truth.json").write_text(json.dumps(gt, indent=2))

    # ---------------- Summary ----------------
    last52 = WEEKS >= WEEKS[-52]
    tot = sum(revenue_total[m][last52].sum() for m in MARKETS)
    print(f"Net revenue, last 52 weeks: EUR {tot / 1e6:.1f}m")
    for m in MARKETS:
        mk = gt["markets"][m]
        print(m, f"share {revenue_total[m][last52].sum() / tot:.1%}", f"spend/rev {mk['spend_share_of_revenue']:.1%}",
              f"media/rev {mk['media_share_of_revenue']:.1%}",
              {c: round(v["roas_total"], 2) for c, v in mk["channels"].items()})
    for k, v in geo_truth.items():
        print(k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()})


if __name__ == "__main__":
    main()
