# Geo test readout: DE paid search and FR TV

## Recommendation

- **Keep TV in France.** Each euro of TV brings back about €1.09 of revenue, and we are 95% confident it is above €1.
- **Plan to cut paid search in Germany, but confirm first.** Each euro brings back about €0.60. Break-even cannot be fully ruled out yet, so check with the MMM or a second test before a large budget move.

![Actual vs expected revenue in the switched-off regions](figures/geo_tests.png)

## Results

| Test | Design | Revenue lost (test + cooldown) | Spend withheld | iROAS | 95% range |
|---|---|---|---|---|---|
| DE paid search off | 20 of 40 regions, 6 weeks from 7 Sep 2026, 2 weeks cooldown | €12,490 | €20,810 | 0.60 | 0.20 to 1.02 |
| FR TV off | 30 of 60 regions, 8 weeks from 4 May 2026, 4 weeks cooldown | €197,811 | €181,338 | 1.09 | 1.01 to 1.17 |

iROAS is net revenue lost divided by spend withheld: euros of revenue per euro of media.

## Method

- **Scaled difference-in-differences:** the control regions, scaled by the pre-test treatment/control ratio (52 weeks), give the revenue the switched-off regions would have earned. The lift is actual minus expected, over the test and cooldown weeks.
- **Region bootstrap:** 1,000 re-draws of regions, with replacement within each group, give the 95% range.
- **Check against the truth:** the simulator's hidden iROAS is 0.58 for DE search and 1.08 for FR TV. Both sit inside the ranges.

Reloom is a fictional marketplace and all data is simulated (seed 20261202). Code: `01_geo_tests.py` (numbers) and `02_geo_chart.py` (chart).
