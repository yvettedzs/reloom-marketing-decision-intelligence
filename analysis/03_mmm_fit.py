"""Fit a Bayesian MMM on Reloom's weekly market data (US left out)."""
import time
import duckdb
from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation

# Part 1: load the data from the dbt mart
con = duckdb.connect("dbt/reloom.duckdb", read_only=True)
df = con.sql("select * from mmm_input_market_weekly where market <> 'US' order by market, week_start").df()
df["trend"] = (df.week_start - df.week_start.min()).dt.days / 365.25   # years since the first week
channels = ["spend_tv", "spend_online_video", "spend_paid_social", "spend_paid_search", "spend_affiliate"]
X = df[["week_start", "market"] + channels + ["free_shipping_promo", "trend"]]
y = df["net_revenue_eur"]
print(f"Rows: {len(df)} ({df.market.nunique()} markets x {df.week_start.nunique()} weeks)")

# Part 2: describe the model
mmm = MMM(
    date_column="week_start",
    target_column="net_revenue_eur",
    channel_columns=channels,
    dims=("market",),                    # one set of channel effects per market
    adstock=GeometricAdstock(l_max=8),   # ads keep working for up to 8 weeks
    saturation=LogisticSaturation(),     # extra spend gives smaller returns
    yearly_seasonality=2,                # smooth yearly cycle
    control_columns=["free_shipping_promo", "trend"],   # trend = organic growth
)

# Part 3: fit it and save the result
start = time.time()
mmm.fit(X, y, draws=1000, tune=1000, chains=4, nuts_sampler="nutpie", random_seed=20261202)
print(f"Fitted in {time.time() - start:.0f} seconds")
mmm.save("analysis/mmm_fit.nc")
print("Saved analysis/mmm_fit.nc")
