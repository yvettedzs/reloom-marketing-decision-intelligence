# Reloom budget shift: readout

## Recommendation
Cut online video, by 30% in five of six markets, and move the money into TV and paid social, keeping each market's budget the same. Roll it out first in Germany, France and the UK, and run it as a geo test in Italy, Poland and Hungary before committing there.

## Why
- The calibrated MMM expects **+EUR 173k revenue over 12 weeks** (94% range EUR 46k to 296k), with a 99% chance the shift pays off.
- The model ranks online video weakest of the three channels, so it is cut by the maximum allowed (30%) everywhere except Italy (-8%).
- The evidence is strongest in the large markets: France TV is calibrated with a geo test, and the big markets have the most spend behind them.

## The plan (weekly spend, EUR)
| Market | TV | Online video | Paid social |
|---|---|---|---|
| DE | 13,028 -> 14,794 (+14%) | 6,914 -> 4,840 (-30%) | 14,050 -> 14,357 (+2%) |
| FR | 23,176 -> 25,165 (+9%) | 16,821 -> 11,775 (-30%) | 24,200 -> 27,257 (+13%) |
| UK | 23,120 -> 27,166 (+17%) | 11,519 -> 8,063 (-30%) | 26,711 -> 26,121 (-2%) |
| IT | 16,749 -> 21,774 (+30%) | 6,105 -> 5,603 (-8%) | 15,075 -> 10,553 (-30%) |
| PL | 13,645 -> 11,203 (-18%) | 6,751 -> 4,726 (-30%) | 14,890 -> 19,358 (+30%) |
| HU | 1,119 -> 783 (-30%) | 843 -> 590 (-30%) | 2,213 -> 2,801 (+27%) |

Full table: `05_budget_shift.csv`.

## How it was done
- Model: the Bayesian MMM calibrated with the two geo tests (`04_mmm_calibrated.py`).
- Optimiser: pymc-marketing `BudgetOptimizerWrapper`, 12 weeks (7 Dec 2026 to 22 Feb 2027), one market at a time.
- Rules: each market keeps its TV + video + social budget; each channel moves at most 30%; search and affiliate are left out because the model overstates them (see `04_mmm_readout.md`).

## Check against the truth (possible only because Reloom is simulated)
- The true gain is **+EUR 4.6k a week, about EUR 55k over 12 weeks (+1.3%)**: real, but about a third of what the model promised.
- Germany, France and the UK gain (+EUR 6.4k a week together); Italy, Poland and Hungary lose a little (-EUR 1.8k a week).
- Lesson: the direction is right where the model has the most evidence, and the size is overstated. Treat MMM budget advice as a ranking to test, not a forecast to bank.

## Next steps
- Geo test the shift in Italy, Poland and Hungary, where the true result was a small loss; start with Italy, the only market where the model cuts social.
- Test paid search in France or the UK, so it can join the next round of budget shifts.
