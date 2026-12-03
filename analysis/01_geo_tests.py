"""Reloom geo test readout: difference-in-differences lift and iROAS,
with a region bootstrap for uncertainty."""
import duckdb
import numpy as np
import pandas as pd

DB = "dbt/reloom.duckdb"
N_BOOT = 1000
SEED = 20261202


def weekly_by_group(regions):
    """One row per week: treatment and control revenue and spend."""
    g = regions.groupby(["week_start", "period", "test_group"])[["net_revenue_eur", "spend_eur"]].sum()
    g = g.unstack("test_group")
    return pd.DataFrame({
        "period": g.index.get_level_values("period"),
        "rev_t": g[("net_revenue_eur", "treatment")].values,
        "rev_c": g[("net_revenue_eur", "control")].values,
        "spend_t": g[("spend_eur", "treatment")].values,
        "spend_c": g[("spend_eur", "control")].values,
    })


def did(w):
    """Scaled difference-in-differences for one test's weekly table."""
    pre, during = w[w.period == "pre"], w[w.period != "pre"]
    test = w[w.period == "test"]
    # how big treatment is relative to control before the test
    rev_ratio = pre.rev_t.sum() / pre.rev_c.sum()
    spend_ratio = pre.spend_t.sum() / pre.spend_c.sum()
    # what treatment would have earned without the switch-off
    counterfactual = during.rev_c.sum() * rev_ratio
    lift = during.rev_t.sum() - counterfactual
    spend_withheld = test.spend_c.sum() * spend_ratio
    return {"lift_eur": lift, "spend_withheld_eur": spend_withheld,
            "iroas": -lift / spend_withheld}


def bootstrap(regions, rng):
    """Redo the DiD on N_BOOT random re-draws of the regions (with replacement)."""
    wide = regions.pivot_table(index=["week_start", "period"], columns=["test_group", "region_id"],
                               values=["net_revenue_eur", "spend_eur"])
    period = wide.index.get_level_values("period")
    results = []
    for _ in range(N_BOOT):
        w = {"period": period}
        for group, tag in [("treatment", "t"), ("control", "c")]:
            rev = wide["net_revenue_eur"][group].to_numpy()   # weeks x regions
            spend = wide["spend_eur"][group].to_numpy()
            # draw as many regions as the group has, repeats allowed
            pick = rng.integers(0, rev.shape[1], size=rev.shape[1])
            w[f"rev_{tag}"] = rev[:, pick].sum(axis=1)
            w[f"spend_{tag}"] = spend[:, pick].sum(axis=1)
        results.append(did(pd.DataFrame(w)))
    return pd.DataFrame(results)


if __name__ == "__main__":
    con = duckdb.connect(DB, read_only=True)
    data = con.sql("select * from geo_experiment_weekly").df()
    rng = np.random.default_rng(SEED)
    for test_id, regions in data.groupby("test_id"):
        r = did(weekly_by_group(regions))
        boot = bootstrap(regions, rng)
        lo, hi = boot.iroas.quantile([0.025, 0.975])
        print(f"{test_id:10} lift €{r['lift_eur']:>10,.0f}   "
              f"iROAS {r['iroas']:.2f}   95% range {lo:.2f} to {hi:.2f}")
