# The launch plan that graded itself

Four AI agents wrote a market research report. On the first run, the report said they had answered all 13 questions. **The script counted seven.**

![Original run. The report claimed 13 answers out of 13. The script counted 7 out of 13.](docs/first-run.png)

The report gave itself a pass on all four targets. It missed every one. Now code writes the scorecard and removes findings whose links never came back in a search. You still have to read each page to see whether it supports the claim.

**[Read the illustrated demo plan](docs/launch-plan.md)** · [See the claim that was removed](docs/launch-plan.md#one-claim-two-answers) · [Run the free demo](#see-it-work-without-any-key)

The numbers above come from the original capstone. The demo uses fictional climbing gyms, invented sources and scripted replies so you can follow the check without spending money.

## How the four agents work

Start with a product, a market, a buyer and competitors. The agents research the market and turn the findings into a launch plan. A separate program checks links before the analysis and again in the finished plan.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.png">
  <img src="docs/how-it-works-light.png" alt="The way from a product brief to a launch plan in eight steps. Brief, Planner, Researcher and Check in the first row, with a way back from Check to Researcher when too many questions are open. Analyst, Strategist, Planner and Report in the second. Check and Report are plain code, the others are AI agents.">
</picture>
</p>

I built it twice, in [CrewAI](src/market_agents/flow.py) and in [n8n](n8n/README.md). Both versions have the same agents, get the same instructions and use the same search server.

## What went wrong on the first run

The planner received the script's measurements and instructions to report them. These are the figures it wrote alongside the actual measurements.

| | The plan said | The script had found |
|---|---|---|
| Questions answered | 13 of 13 | 7 of 13 |
| Good sources | 8 of 13 | 4 of 14 |
| Links | 0 broken | 3 that no search had returned |
| Time | under 15 minutes | 20.4 minutes |

The original check counted links missing from the search results. Whether a page still opens is a separate test. Here is what changed after that run.

- **Code compares the links.** The search server keeps a receipt for every result it hands out. A finding counts only when its link is on a receipt.
- **Open questions go back.** When fewer than 9 in 10 questions have an answer, the researcher looks again, once.
- **A finding that fails is taken out,** and so is every line of text that mentions it. The analyst never sees either.
- **Code writes the last section of the plan.** It says what was measured, also when that looks bad. A verdict that the model adds on its own is deleted.

## See it work without any key

You need [uv](https://docs.astral.sh/uv/). Nothing here costs money.

```
git clone https://github.com/elmahdy-art/market-research-agents
cd market-research-agents
uv run demo
```

The first time, uv installs about 550 MB of packages. After that the demo takes a few seconds.

The agents, the search server and the check in it are the real ones. The model's answers are scripted, and the web is seven invented pages about climbing gyms. The script makes the researcher invent a link, and it makes the planner close with "Every check has passed." Code replaces that sentence with this:

| Check | Target | Measured | Result |
|---|---|---|---|
| Questions answered with a real source | 90% or more | 5 of 5 (100%) | met |
| Findings from official or well known sources | 80% or more | 5 of 6 (83.3%) | met |
| Links that no search had returned | 0 | 1 | missed |

You can read the plan and every step on the way to it in `output/demo`.

## Use it on a real market

**Check the cost before starting.** The Python commands below ask for confirmation when you use Claude, unless you supply `--yes`. A local model can still use your search quota. The [live n8n workflow](n8n/README.md#run-it-for-real) starts without a confirmation prompt and can incur charges immediately. Use the scripted demo first.

1. Copy `.env.example` to `.env`. Put in an API key from [Anthropic](https://platform.claude.com) and one from [SerpAPI](https://serpapi.com), which does the Google searches.
2. Run the [example](briefs/support-assistant-india.json) with `uv run research`. It plans the launch of an AI assistant for the support teams of Indian banks, against Freshworks, Zendesk and Intercom.
3. For your own product, type `uv run chat` and answer six questions. Or write a file like the example and give its name to `uv run research`.

Each Python run writes to its own folder in `output`.

| File | What is in it |
|---|---|
| `01-questions.md` | what the planner wants to know |
| `02-research.md` | everything the researcher wrote. There is a second file if it had to look again |
| `03-checked-research.md` | what was left after the check. The analyst and the strategist see only this |
| `04-analysis.md`, `05-strategy.md` | their work |
| `06-launch-plan.md` | the finished plan |
| `checks.json`, `findings.json` | the measurements, and every finding with its link, kept or removed |
| `receipts.jsonl` | every result that the search tools returned |
| `run.json` | the time, the tokens of each step and the cost |

To try every link of a finished run, type `uv run check-links` and the name of its folder.

## The same thing in n8n

The screenshot shows the scripted demo. With live credentials, check the brief and your spending limits before you start. n8n does not pause for approval.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/n8n-dark.png">
  <img src="docs/n8n-light.png" alt="The workflow in n8n after a run of the demo. The first check found too few answers, so the green line goes through the second look before it reaches the analyst.">
</picture>
</p>

This is the demo after it ran in n8n. The first check found too few answers, so the green line takes the way through the second look. n8n can also put the finished plan into a Google Doc and save it as a PDF. [Its own page](n8n/README.md) says how to run it.

## What it has done so far

This repo is a rewrite. These are the runs of the original in December 2026, all on the example brief. The targets are 90% of the questions answered, 80% good sources, no made up links and 15 minutes.

| Run | Answered | Good sources | Made up links | Minutes | Cost |
|---|---|---|---|---|---|
| 1. gpt-oss-20b on my own PC | 7 of 13 | 29% | 3 | 20.4 | free |
| 2. Claude Sonnet 5.5 | 14 of 14 | 43% | 0 | 17.5 | $2.54 |
| 3. with a tool that searches trusted sites first | 14 of 14 | 91% | 0 | 20.4 | $2.36 |
| 4. told to think a little less | 15 of 15 | 82% | 0 | 12.4 | $1.32 |
| 5. the same again | 12 of 15 | 79% | 0 | 12.2 | $1.04 |
| 6. the same again | 14 of 15 | 72% | 0 | 12.1 | $1.16 |
| 7. the same in n8n | 15 of 15 | 86% | 0 | 10.5 | $0.69 or more |
| 8. the same, started from the chat | 15 of 15 | 78% | 0 | 11.4 | $1.22 |

Runs 4 and 7 met all four targets. The model changed after run 1 as well, so the better model explains part of that step.

The rewrite has a simpler rule for what a good source is. Marked with it, every one of those runs meets and misses the same targets as before. It also checks the finished plan, which the original didn't, and in the plan of run 1 it finds a fourth made up link. At the very end, the planner had turned a real PwC address into one that no search had returned.

The rewrite has not had a full run on Claude yet. It ran on two models on my own PC, with the search results of December in place of Google. gpt-oss-20b got from the brief to a plan twice, in one minute and in two and a half, but left most questions open. Qwen3.8 27B did the research well: 13 of 14 questions answered in the first round, 77% good sources and no made up link. Then it used up its memory while it thought about the strategy, so there is no finished plan from it.

## What to know before you trust a plan

- **A real link is not a checked fact.** The code knows that a search returned the page. It doesn't know if the page says what the finding says. Open the links of the facts you want to rely on.
- **No two runs are alike.** Three runs with the same settings agreed on all ten list prices that were compared. Only one of the three met all four targets.
- **Some real links are dead.** In the two best runs, 4 of 55 and 2 of 49 did not open.
- **Small models make things up.** gpt-oss-20b invented links in all six of its runs, between 3 and 19 each time. The check catches them, but then there is little left to write a plan from.
- **CrewAI gives up on a tool after 30 seconds.** In one run that cut off ten calls. The n8n version waits longer.
- **The free SerpAPI plan had 250 searches a month** in December. A run on Claude took between 34 and 61 of them, and the one on Qwen 90.

The researcher reads pages written by strangers. It is told to ignore instructions in them, and the page reader refuses addresses on your own computer or network. None of its tools can change anything.

## How it is built

| File | What it does |
|---|---|
| [`flow.py`](src/market_agents/flow.py) | the way through the steps, as a CrewAI Flow |
| [`prompts.py`](src/market_agents/prompts.py) | every word the agents are told, for both versions |
| [`team.py`](src/market_agents/team.py) | the four agents and the model they share |
| [`server.py`](src/market_agents/server.py) | the search server: eight tools over [MCP](https://modelcontextprotocol.io), behind a key |
| [`web.py`](src/market_agents/web.py) | searching, reading pages, rating sources, keeping receipts |
| [`evidence.py`](src/market_agents/evidence.py) | the check |
| [`report.py`](src/market_agents/report.py) | the last section of the plan |
| [`demo.py`](src/market_agents/demo.py), [`pretend.py`](src/market_agents/pretend.py) | the demo, its scripted model and its invented web |
| [`n8n`](n8n/README.md) | the n8n version, with [the check in JavaScript](n8n/nodes/check.js) |

A source is official when it belongs to one of the competitors, a public body named in the brief, or any government, university or international organization. Eleven news and analyst sites, such as Reuters and Gartner, count as well known. Everything else is "other", and no more than 20% of the findings should come from there.

## How it was tested

```
uv run pytest
```

| What was tried | Result |
|---|---|
| The tests, free and offline, in about ten seconds | 106 pass |
| Rules broken on purpose, to see if a test notices ([`break_it.py`](tests/break_it.py)) | 66 of 66 noticed |
| The demo in CrewAI and in n8n, file by file | all eight files are the same |
| The eight December runs, marked again | the same targets met and missed, and the PwC link found |

It was built and tested on Windows 11, with Python 3.13, CrewAI 1.15 and n8n 2.50. Nobody has tried it on a Mac or on Linux yet. The Google Doc step in n8n has made a real document in the original only. In the rewrite it was compared with that one, setting by setting.

## Where it comes from

This was my capstone project in Virginia Tech's [Applied Agentic AI program](https://badges.parchment.com/public/assertions/TQ6Io6Y8RkeefGAic9ivXQ), which I finished in December 2026. The task was to build one system twice, in CrewAI and in n8n. What I handed in had started from the course's notebook. For this repo the course's half was written new, so none of its material is in here.

## My role

I'm [Mohamed Elmahdy](https://elmahdy.art), a graphic designer in Washington, DC. I compared the reports with the script's measurements. After the first run I wanted the final plan to show a failed check even if the writer called it a pass. I set the rules and directed the work, with AI as my tool for the code. The [sample plan](docs/launch-plan.md) shows the result.

## License

The [MIT License](LICENSE) covers the code in this repository. It excludes fonts and artwork, including illustrations, screenshots and graphics. Third party materials retain their own licenses.
