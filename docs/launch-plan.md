# A booking app for climbing gyms in Portugal

**Scripted demo.** The gyms, companies, prices and sources below are fictional. This is an edited reading copy of the demo, with the original output linked below. The figures here come from a different run than the 13 questions in the [original capstone](../README.md#what-went-wrong-on-the-first-run).

![Demo launch plan. Start with gyms that have one hall. Compare monthly prices, follow a three month launch schedule and check the source log. All figures are fictional.](launch-plan.png)

[Read the original demo output](demo-output.md) · [See the scripted sources and responses](../src/market_agents/demo.py) · [Run it yourself](../README.md#see-it-work-without-any-key)

## One claim, two answers

**First draft.** The researcher claimed that gyms had to keep signed waivers for **ten years**. It cited a page that the search tools had never returned. The check removed the claim and its link.

**Second search.** A page on the fictional sports office website said **three years**, with deletion within 30 days on request. The link appeared in the search log, so the finding reached the analyst. The code checks where a link came from. A person still needs to read the source.

The fabricated link stays on the scorecard even after its removal. The [end to end test](../tests/test_whole_run.py) checks that the original claim disappears before the analysis and that the missed target remains visible.

## The market

The demo's sports office counts 84 gyms in 2026, up from 61 in 2023. Two out of three operate a single hall. The proposal is to start with these smaller gyms. How many owners would switch is still unknown.

| Competitor | Monthly price in the demo |
|---|---|
| Belaybook | €39 for one hall or €89 for three |
| Chalkline | €55 for one plan with all features |

## The first 90 days

These are targets in the plan. The demo does not track actual sales.

| Days | Owner | Proposed action | Target |
|---|---|---|---|
| 1 to 30 | Product | Build the waiver reminder | Delete a waiver within 30 days of a request |
| 31 to 60 | Sales | Bring three gyms on board | All three take every booking through the app |
| 61 to 90 | Founder | Demonstrate it at the spring meeting | Ten gyms request a trial |

## What the script measured

| Check | Target | Measured | Result |
|---|---|---|---|
| Questions with a source in the demo | At least 90% | 5 of 5 | Met |
| Findings from sources rated official or well known | At least 80% | 5 of 6 | Met |
| Links absent from search results | 0 | 1 | Missed |
| Total time | Under 15 minutes | Under one minute with scripted replies | Met |

[Back to the project](../README.md)
