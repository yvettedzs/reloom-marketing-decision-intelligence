# Reloom: Bayesian MMM and geo tests for a second-hand marketplace

Reloom is a fictional second-hand marketplace, mainly fashion, in seven markets: France, Germany, Italy, Poland, Hungary, the UK and, since January 2026, the US. It earned about €100m in net revenue in the 12 months to November 2026, and is growing by about 30% a year. All data is simulated, so every estimate can be checked against the known truth.

## Recommendation

- **Move budget from online video to TV and paid social.** Switch Germany, France and the UK now; in Italy, Poland and Hungary, first test it in half of each country's regions, with the other half as control.
- **Use the MMM for TV, online video and paid social only.** It overstates paid search and affiliate, whose budgets follow demand, so keep them out of budget decisions until they are tested.
- **Run the next geo test on paid search in the UK or France.** Both spend heavily on search, where the model is least reliable.

Online video means paid video ads shown online, such as YouTube and streaming TV ads.

## Evidence

**1. Geo tests: media switched off in half the regions**

![Actual vs expected revenue in the switched-off regions](analysis/figures/geo_tests.png)

| Test | iROAS | 95% range | Truth |
|---|---|---|---|
| DE paid search off, 6 weeks from Sep 2026 | 0.60 | 0.20 to 1.02 | 0.58 |
| FR TV off, 8 weeks from May 2026 | 1.09 | 1.01 to 1.17 | 1.08 |

iROAS is the revenue lost per euro of media withheld. Both ranges include the true value. Full readout: [analysis/01_geo_tests_readout.md](analysis/01_geo_tests_readout.md).

**2. Bayesian MMM, calibrated with the geo tests**

| Channel | Average ROAS error vs truth | Use for decisions? |
|---|---|---|
| TV | 0.34 | Yes |
| Online video | 0.30 | Yes |
| Paid social | 0.62 | Yes, with care |
| Paid search | 4.58 | No, test first |
| Affiliate | 4.87 | No, test first |

Calibration cut the ROAS of DE paid search from 1.97 to 0.73 (truth 0.67). Full readout: [analysis/04_mmm_readout.md](analysis/04_mmm_readout.md).

**3. Budget shift, checked against the truth**

| | Model forecast | Simulated truth |
|---|---|---|
| Revenue gain over 12 weeks | +€173k (94% range €46k to €296k) | +€55k (+1.3%) |

Germany, France and the UK gain; Italy, Poland and Hungary lose a little. The direction is right but the gain is about 3 times too high, so use the model to decide which channels to grow or cut, and a geo test to measure how much it gains. Full readout: [analysis/05_budget_readout.md](analysis/05_budget_readout.md).

## Limits of the model

- **Sampling checks can pass on a wrong model.** The first MMM passed every sampling check (R-hat 1.003, 0 divergences) but gave ROAS up to 29, because it credited Reloom's organic growth to media; adding a trend fixed it.
- **The MMM overstates channels that chase demand.** Search and affiliate budgets rise when demand is already high, so spend and revenue move together without one causing the other; only experiments separate the two.
- **A geo test only corrects the market it ran in.** The German search test fixed German search, but search in the other markets stayed too high; a hierarchical model, which links the markets, would let one test improve them all.

## How it was built

1. **Simulator** (`sim/`): three years of daily spend and revenue for 7 markets and two geo tests, with known true channel effects, including carryover, diminishing returns and spillover within shipping pools.
2. **dbt on DuckDB** (`dbt/`): 5 staging, 3 intermediate and 3 mart models, checked by 31 data tests, turn the raw files into weekly modelling tables.
3. **Geo tests** (`analysis/01`, `02`): scaled difference-in-differences, with a 1,000-draw region bootstrap for the 95% range.
4. **Bayesian MMM** (`analysis/03`, `04`): pymc-marketing with adstock, saturation, seasonality, a promo flag and a trend, then calibrated with both geo tests.
5. **Budget optimiser** (`analysis/05`): a 12-week shift across TV, online video and paid social, each channel within 30% of current spend, each market's total unchanged.

## Run it yourself

```
sim/            simulator: writes data/raw/ and data/ground_truth.json
data/raw/       simulated daily CSVs
dbt/            staging, intermediate and mart models, tests
analysis/       numbered scripts, readouts and figures/
```

From the repo root, with Python 3.13:

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash; on Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
python sim/simulate.py
cd dbt && dbt build --profiles-dir . && cd ..
python analysis/01_geo_tests.py
python analysis/02_geo_chart.py
python analysis/03_mmm_fit.py
python analysis/04_mmm_calibrated.py
python analysis/05_budget_shift.py
```

The two MMM fits take about 5 to 20 minutes each on a laptop. All random parts use seed 20261202, so the numbers match the readouts.

**Tools:** Python, pandas, DuckDB, dbt, pymc-marketing (PyMC, nutpie), matplotlib.

Reloom is fictional and all data is simulated.
