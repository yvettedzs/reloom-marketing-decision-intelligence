# MCP tools checked against the planted truth

| # | Tool | Check | Result | Detail |
|---|---|---|---|---|
| 1 | `get_model_health` | R-hat <= 1.01, ESS >= 400, 0 divergences | PASS | R-hat 1.004, ESS 1547, 0 divergences |
| 2 | `get_channel_roi` | DE search inside geo-test range 0.20-1.02 | PASS | model 0.73, geo 0.60, truth 0.67 |
| 2 | `get_channel_roi` | Truth inside 94% HDI for >= 75% of TV/video/social | PASS | 14 of 18 (78%) |
| 3 | `get_marginal_roi` | Worst channel for the next euro matches truth in >= 4 of 6 markets | PASS | 4 of 6 markets |
| 4 | `get_contribution_breakdown` | True media share inside 94% HDI in >= 4 of 6 markets | FAIL | 1 of 6 markets (model 34% vs truth 18% on average: search and affiliate inflated) |
| 4 | `get_contribution_breakdown` | True TV/video/social share inside 94% HDI for >= 75% | PASS | 14 of 18 |
| 5 | `get_response_curve` | True carryover inside 94% HDI for >= 75% of TV/video/social | PASS | 16 of 18 |
| 6 | `simulate_budget_change` | True gain is positive and inside the 94% HDI | FAIL | model EUR 171,647 (58,344 to 291,272), truth EUR 54,912 |
| 7 | `recommend_budget_mix` | Same direction as 05_budget_shift.py for >= 14 of 18 moves | PASS | 15 of 18 |
| 7 | `recommend_budget_mix` | Recommended mix gains revenue in truth | PASS | truth EUR 42,573 over 12 weeks |
| 8 | `get_trust_level` | Average ROAS error: high < medium < low | PASS | high 0.23, medium 0.43, low 3.02 |
| 9 | `suggest_next_test` | Top pick has a ROAS error above the median | PASS | UK paid_search: error 5.43 vs median 0.55 |

10 of 12 checks pass.
