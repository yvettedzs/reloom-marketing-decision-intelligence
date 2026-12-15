# Reloom: Bayesian MMM and geo tests for a second-hand marketplace

Reloom is a fictional second-hand marketplace, mainly fashion, operating in seven markets: France, Germany, Italy, Poland, Hungary, the UK and, since January 2026, the US. It earned about €100m in net revenue in the 12 months to November 2026, and is growing by about 30% a year. All data is simulated, so every estimate can be checked against the known truth.

A one-page summary with interactive charts is at [yvettedzs.github.io/reloom-marketing-decision-intelligence](https://yvettedzs.github.io/reloom-marketing-decision-intelligence/).

## Recommendations

Ranked by the net revenue at stake.

1. **Move budget from online video to TV and paid social.** This is the only step with a measured gain: +€173k expected, +€55k true over 12 weeks. Switch Germany, France and the UK now. In Italy, Poland and Hungary, test it first in half of each country's regions, with the other half as control.
2. **Use the model for TV, online video and paid social only.** It overstates paid search and affiliate, whose budgets follow demand, so keep them out of budget decisions until they are tested. They take a quarter of the media budget, so following the model there could move a lot of money into the wrong channels.
3. **Run the next geo test on paid search in the UK or France.** Both spend heavily on search, where the model is least reliable. The test pays off later, by letting search join the next budget shift.

Online video means paid video ads shown online, such as YouTube and streaming TV ads. Revenue means net revenue (fees), not gross merchandise value.

## How revenue is driven

The diagram shows what drives Reloom's revenue in the simulation, and which parts the model can see. The dashed orange arrows are hidden demand, which raises both paid search and affiliate spend and revenue but is not in the data. That is why the model overstates those two channels. Spillover to other markets in the same pool is also left out.

![What drives Reloom's revenue, and what the model can see](analysis/figures/dag.png)

Orange: hidden, not in the data. Grey: outside the model. Media works on revenue through carryover and diminishing returns (adstock and saturation).


## Evidence

**1. Geo tests measure what the media is worth**

![Actual vs expected revenue in the switched-off regions](analysis/figures/geo_tests.png)

| Test | iROAS | 95% range | Truth |
|---|---|---|---|
| DE paid search off, 6 weeks from Sep 2026 | 0.60 | 0.20 to 1.02 | 0.58 |
| FR TV off, 8 weeks from May 2026 | 1.09 | 1.01 to 1.17 | 1.08 |

iROAS is the revenue lost per euro of media withheld. Both ranges include the true value. Full readout: [analysis/01_geo_tests_readout.md](analysis/01_geo_tests_readout.md).

**2. Which channels to trust the model on**

| Channel | Average ROAS error vs truth | Use for decisions? |
|---|---|---|
| TV | 0.34 | Yes |
| Online video | 0.30 | Yes |
| Paid social | 0.62 | Yes, with care |
| Paid search | 4.58 | No, test first |
| Affiliate | 4.87 | No, test first |

Calibration cut the ROAS of DE paid search from 1.97 to 0.73 (truth 0.67). Full readout: [analysis/04_mmm_readout.md](analysis/04_mmm_readout.md).

**3. The model gets the direction right but overstates the gain**

| | Model forecast | Simulated truth |
|---|---|---|
| Revenue gain over 12 weeks | +€173k (94% range €46k to €296k) | +€55k (+1.3%) |

Germany, France and the UK gain. Italy, Poland and Hungary lose a little. The true gain is a third of the forecast, so use the model to rank what to grow or cut, and a geo test to measure how much it gains. Full readout: [analysis/05_budget_readout.md](analysis/05_budget_readout.md).

## Limits of the model

Ranked by how much each could mislead a budget decision.

1. **The model overstates channels that chase demand.** Its paid search and affiliate returns are off by about 4.6 and 4.9, on a quarter of the media budget. Only experiments separate their effect from the demand they follow.
2. **Sampling checks can pass on a wrong model.** The first fit passed every check (R-hat 1.003, 0 divergences) but gave returns up to 29, because it credited Reloom's organic growth to media. Adding a trend fixed it.
3. **A geo test only corrects the market it ran in.** A hierarchical model would fix this. It treats the markets as related: each market's return is pulled towards a shared European average, so a test in Germany also sharpens the estimates for France or Italy, most of all where data is thin.

## Ask the model questions in Claude

`mcp_server/` turns the calibrated model into an MCP server, so Claude can answer budget questions with the model's own numbers. Open the repo in Claude Code and it connects through `.mcp.json`.

| Tool | Question it answers |
|---|---|
| `get_model_health` | Did the fit converge, and how well does it fit the data? |
| `get_channel_roi` | What did each channel return per euro in the past? |
| `get_marginal_roi` | Where should the next euro go? |
| `get_contribution_breakdown` | What share of revenue did each channel drive? |
| `get_response_curve` | How fast does a channel saturate, and how long do its ads keep working? |
| `simulate_budget_change` | What happens if I move money between channels? |
| `recommend_budget_mix` | What is the best mix of TV, online video and paid social? |
| `get_trust_level` | Which results can I believe? |
| `suggest_next_test` | Where would the next geo test teach the most? |

Every answer carries a 94% HDI and a trust level. Asked "If the UK moves €3,000 a week from online video to paid social for 12 weeks, what happens?", Claude answered +€11k (94% HDI −€33k to +€50k, 70% chance of a gain) and flagged both channels as low trust. The simulated truth is +€8.5k.

**Checked against the truth:** 10 of 12 checks pass ([analysis/07_mcp_validation.md](analysis/07_mcp_validation.md)). The two failures are the model's known weaknesses. It credits paid advertising with 34% of revenue, against a true 18%, because search and affiliate are inflated. And for the budget shift the server forecasts +€172k (94% HDI €58k to €291k, a quicker steady-state estimate than the range above), so the true +€55k falls just below it. The server never reads the truth file.

## How it was built

1. **Simulator** (`sim/`): three years of daily spend and revenue for 7 markets and two geo tests, with known true channel effects, including carryover, diminishing returns and spillover within shipping pools.
2. **dbt on DuckDB** (`dbt/`): 5 staging, 3 intermediate and 3 mart models, checked by 31 data tests, turn the raw files into weekly modelling tables.
3. **Geo tests** (`analysis/01`, `02`): scaled difference-in-differences, with a 1,000-draw region bootstrap for the 95% range.
4. **Bayesian MMM** (`analysis/03`, `04`): pymc-marketing with adstock, saturation, seasonality, a promo flag and a trend, then calibrated with both geo tests.
5. **Budget optimiser** (`analysis/05`): a 12-week shift across TV, online video and paid social, each channel within 30% of current spend, each market's total unchanged.
6. **MCP app** (`analysis/07`, `mcp_server/`): the fit is reduced to 500 posterior draws in a 450 KB file, so the server needs only numpy and scipy, not PyMC. A separate script scores every tool against the truth.

## Run it yourself

```
sim/            simulator: writes data/raw/ and data/ground_truth.json
data/raw/       simulated daily CSVs
dbt/            staging, intermediate and mart models, tests
analysis/       numbered scripts, readouts and figures/
mcp_server/     MCP server and the model summary it reads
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
python analysis/07_mcp_data.py
python analysis/07_validate_mcp.py
```

For the MCP app, open the folder in Claude Code and allow `reloom-mmm`. On Mac or Linux, change `.venv/Scripts/python.exe` to `.venv/bin/python` in `.mcp.json`.

The two MMM fits take about 5 to 20 minutes each on a laptop. All random parts use seed 20261202, so the numbers match the readouts.

**Tools:** Python, pandas, DuckDB, dbt, pymc-marketing (PyMC, nutpie), matplotlib, MCP Python SDK.

Reloom is fictional and all data is simulated.
