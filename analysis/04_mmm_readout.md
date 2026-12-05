# MMM readout: Reloom channel ROAS, calibrated with geo tests

## Recommendation

- **Use the MMM for TV, online video and paid social decisions.** For these channels its ROAS is within about 0.3 to 0.6 of the truth on average, and it agrees with the FR TV geo test.
- **Do not trust the MMM's search or affiliate ROAS until they are tested.** In untested markets it puts them at about 2 to 10, while the truth is about 0.7 to 1.4. These budgets follow demand, so the model credits them with sales that would have happened anyway.
- **Run the next geo test on paid search in the UK or France.** Both have large search budgets and the model is most likely wrong there, so one test is worth more than another year of data.

## Results

| Tested channel | MMM before calibration | MMM after calibration | Geo test iROAS (95% range) | Truth |
|---|---|---|---|---|
| DE paid search | 1.97 | **0.73** | 0.60 (0.20 to 1.02) | 0.67 |
| FR TV | 1.28 | 1.25 | 1.09 (1.01 to 1.17) | 1.65 |

Average error against the truth across the 6 markets:

| Channel | Before | After |
|---|---|---|
| TV | 0.33 | 0.34 |
| Online video | 0.28 | 0.30 |
| Paid social | 0.64 | 0.62 |
| Paid search | 4.77 | 4.58 |
| Affiliate | 4.89 | 4.87 |

ROAS here is the model's average incremental ROAS over 3 years: revenue the model says a channel caused, divided by its spend. Truth is the simulator's own-market ROAS.

## What we learnt

- **A healthy fit is not a right model.** The first fit passed every sampling check (R-hat 1.003, smallest ESS 2,324, 0 divergences) but gave ROAS up to 29, because Reloom's 30% a year organic growth was credited to media. Adding a trend fixed it.
- **The MMM overstates demand-chasing channels.** Search and affiliate budgets rise when demand is already high, so spend and revenue move together without one causing the other. Only experiments separate the two.
- **Calibration fixes what it touches.** The DE search test moved that cell from 1.97 to 0.73, close to the truth, but each market has its own channel effects, so the other markets did not move. A next version could share information across markets.

## Method

- **Model:** pymc-marketing Bayesian MMM on weekly revenue for 6 markets (US left out: only 47 weeks), with geometric adstock (up to 8 weeks), logistic saturation, yearly seasonality, a free-shipping promo flag and a linear trend.
- **Calibration:** each geo test enters as a lift measurement (spend switched off, revenue lost, its uncertainty), so the fitted saturation curve must agree with it.
- **Fit:** 4 chains of 1,000 draws with nutpie, seed 20261202.

Reloom is a fictional marketplace and all data is simulated. Code: `03_mmm_fit.py` (uncalibrated) and `04_mmm_calibrated.py` (calibrated).
