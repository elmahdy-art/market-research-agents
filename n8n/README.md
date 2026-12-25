# The n8n version

The same four agents as a workflow you can watch. They get the same words as in the CrewAI version, use the same search server and go through the same check. At the end n8n also turns the plan into a Google Doc and a PDF.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/n8n-dark.png">
  <img src="../docs/n8n-light.png" alt="The workflow in n8n after a run. Brief, Planner, Researcher and Check, then the question Enough answers. From there a second round of research, and on to Analyst, Strategist, the planner writing the plan, the measured section, the Google Doc, the PDF and the run log.">
</picture>

## Try it without keys

You need [uv](https://docs.astral.sh/uv/) and [Node](https://nodejs.org). In the main folder of the project, bring the workflow and its three credentials into n8n:

```
npx n8n import:credentials --input=n8n/credentials.json
npx n8n import:workflow --input=n8n/workflow.json
```

There is no key in either file. The credentials read their keys from the environment while n8n runs.

Start the scripted model and the invented web of the demo, and leave them running:

```
uv run demo --n8n
```

In a second terminal, start n8n. On Windows:

```
pwsh -File n8n/start-n8n.ps1 -Demo
```

On a Mac or Linux:

```
export ANTHROPIC_API_KEY=demo SEARCH_SERVER_KEY=demo ANTHROPIC_BASE_URL=http://127.0.0.1:8792
export N8N_BLOCK_ENV_ACCESS_IN_NODE=false
npx n8n
```

Open http://localhost:5678, then the workflow **Market research agents**, and press **Execute workflow**. The researcher makes up a link on purpose, so you can see the check send it back for a second look. The two Google steps fail quietly until you connect an account.

## Run it for real

1. Fill in `.env`, as in the [main README](../README.md#use-it-on-a-real-market), and also `SEARCH_SERVER_KEY`. Any long random text will do. It keeps other programs out of your search server.
2. Start the search server with `uv run server`.
3. Start n8n with `pwsh -File n8n/start-n8n.ps1`. On a Mac or Linux, export the real `ANTHROPIC_API_KEY` and `SEARCH_SERVER_KEY`, leave out `ANTHROPIC_BASE_URL`, and start it as above.
4. Press **Execute workflow**. That runs the example brief.

n8n doesn't ask before it spends money, so check the brief first. To use your own, publish the workflow and send the brief to it:

```
curl -X POST http://localhost:5678/webhook/launch-plan -H "content-type: application/json" -d @briefs/support-assistant-india.json
```

Give `uv run server` the same file, so it knows whose own sites count as official: `uv run server briefs/yours.json`.

**The Google Doc.** Open the credential **Google Drive (your account)** in n8n and sign in. n8n's guide explains [how to set that up](https://docs.n8n.io/integrations/builtin/credentials/google/).

## Read a finished run

```
uv run n8n/measure_run.py
```

It writes the newest run into `output`, in the same files as the CrewAI version, so you can compare the two. It reads a copy of n8n's database and changes nothing.

## What is different here

| | CrewAI | n8n |
|---|---|---|
| The way through the steps | a `Flow` in Python | nodes and lines |
| The check | [`evidence.py`](../src/market_agents/evidence.py) | [`nodes/check.js`](nodes/check.js) |
| Where the links come from | the search server remembers them | the researcher hands on every tool result |
| When a model call fails | CrewAI tries again, then the run stops | n8n tries three times, then the run stops |
| A slow search | CrewAI gives up after 30 seconds | the limit is set to 120 |
| Tokens | exact | n8n's own estimate, without Claude's thinking |

The two checks are separate code, so [a test](../tests/test_n8n.py) gives both the same messy research and compares the marks and the text that is left. On the demo market both versions write the same plan, letter by letter.

## Change it

The prompts are in [`prompts.py`](../src/market_agents/prompts.py) and the code of the nodes is in [`nodes`](nodes). After a change, put them into the workflow and import it again:

```
uv run n8n/sync.py
```

It was built and tested with n8n 2.50 on Windows. I haven't tried n8n in Docker. There the search server is on another computer from n8n's point of view, so the address in the two search nodes has to change.
