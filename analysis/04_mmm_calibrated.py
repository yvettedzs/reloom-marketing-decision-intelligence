"""Refit the Reloom MMM, calibrated with the two geo test results."""
import time
import duckdb
import pandas as pd
from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation

# Part 1: load the data (same as 03_mmm_fit.py)
con = duckdb.connect("dbt/reloom.duckdb", read_only=True)
df = con.sql("select * from mmm_input_market_weekly where market <> 'US' order by market, week_start").df()
df["trend"] = (df.week_start - df.week_start.min()).dt.days / 365.25
channels = ["spend_tv", "spend_online_video", "spend_paid_social", "spend_paid_search", "spend_affiliate"]
X = df[["week_start", "market"] + channels + ["free_shipping_promo", "trend"]]
y = df["net_revenue_eur"]

# Part 2: the geo test results, per week of the test (from 01_geo_tests.py)
#   x       = normal weekly spend in the whole market before the test
#   delta_x = weekly spend switched off
#   delta_y = weekly revenue lost (test + cooldown, spread over test weeks)
#   sigma   = uncertainty of delta_y, from the bootstrap 95% range
lift = pd.DataFrame([
    {"market": "DE", "channel": "spend_paid_search", "x": 6937, "delta_x": -3468,
     "delta_y": -12490 / 6, "sigma": (1.02 - 0.20) / 3.92 * 3468},
    {"market": "FR", "channel": "spend_tv", "x": 42712, "delta_x": -22667,
     "delta_y": -197811 / 8, "sigma": (1.17 - 1.01) / 3.92 * 22667},
])
print(lift.round(0).to_string(index=False))

# Part 3: same model as before, plus the geo tests, then fit and save
mmm = MMM(
    date_column="week_start",
    target_column="net_revenue_eur",
    channel_columns=channels,
    dims=("market",),
    adstock=GeometricAdstock(l_max=8),
    saturation=LogisticSaturation(),
    yearly_seasonality=2,
    control_columns=["free_shipping_promo", "trend"],
)
mmm.build_model(X, y)
mmm.add_lift_test_measurements(lift)
start = time.time()
mmm.fit(X, y, draws=1000, tune=1000, chains=4, nuts_sampler="nutpie", random_seed=20261202)
print(f"Fitted in {time.time() - start:.0f} seconds")
mmm.save("analysis/mmm_calibrated.nc")
print("Saved analysis/mmm_calibrated.nc")
