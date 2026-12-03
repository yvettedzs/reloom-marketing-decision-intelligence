"""Chart: actual vs expected revenue in the switched-off regions, per geo test."""
import duckdb
import matplotlib.pyplot as plt
import pandas as pd

DB = "dbt/reloom.duckdb"
OUT = "analysis/figures/geo_tests.png"
TITLES = {"de_search": "DE paid search off (20 of 40 regions)",
          "fr_tv": "FR TV off (30 of 60 regions)"}

con = duckdb.connect(DB, read_only=True)
weekly = con.sql("""
    select test_id, week_start, period,
        sum(net_revenue_eur) filter (where test_group = 'treatment') as rev_t,
        sum(net_revenue_eur) filter (where test_group = 'control')   as rev_c
    from geo_experiment_weekly
    group by all
    order by test_id, week_start
""").df()

fig, axes = plt.subplots(2, 1, figsize=(9, 7))
for ax, (test_id, w) in zip(axes, weekly.groupby("test_id")):
    pre = w[w.period == "pre"]
    # expected revenue without the switch-off = control x pre-test ratio
    w = w.assign(expected=w.rev_c * pre.rev_t.sum() / pre.rev_c.sum())
    w = w[w.week_start >= w[w.period != "pre"].week_start.min() - pd.Timedelta(weeks=16)]
    for period, shade in [("test", 0.12), ("cooldown", 0.06)]:
        p = w[w.period == period]
        ax.axvspan(p.week_start.min(), p.week_start.max() + pd.Timedelta(weeks=1), color="#666666", alpha=shade, lw=0)
        ax.text(p.week_start.min(), 1.0, f" {period}", transform=ax.get_xaxis_transform(),
                va="top", fontsize=9, color="#666666")
    ax.plot(w.week_start, w.expected / 1000, color="#f47230", lw=2, ls="--", label="Expected (from control regions)")
    ax.plot(w.week_start, w.rev_t / 1000, color="#257de0", lw=2, label="Actual (switched-off regions)")
    ax.set_title(TITLES[test_id], loc="left", fontsize=11, color="#191919")
    ax.set_ylabel("Weekly revenue (€k)", color="#666666")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.8)
    ax.tick_params(colors="#666666")
axes[0].legend(frameon=False, loc="lower left", fontsize=9)
fig.suptitle("Reloom geo tests: revenue fell below expected once ads were switched off",
             x=0.01, ha="left", fontsize=12, color="#191919")
fig.tight_layout()
fig.savefig(OUT, dpi=150)
print(f"Saved {OUT}")
