"""Breaks one rule at a time, in a copy, and looks if a test notices.

    uv run tests/break_it.py

Free and offline. It takes about half a minute.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC, NODES = "src/market_agents/", "n8n/nodes/"

# file, the line as it is, the broken line, the tests that should notice
RULES = [
    # the check
    (SRC + "evidence.py", "ANSWERED = 0.90", "ANSWERED = 0.70", "evidence"),
    (SRC + "evidence.py", "TRUSTED = 0.80", "TRUSTED = 0.60", "evidence"),
    (SRC + "evidence.py", "seconds < MINUTES * 60", "seconds <= MINUTES * 60", "evidence"),
    (SRC + "evidence.py", "(kept if rating else cut)", "(kept if rating or finding.get('link') else cut)", "evidence"),
    (SRC + "evidence.py", 'json.loads(blocks[-1])', 'json.loads(blocks[0])', "evidence"),
    (SRC + "evidence.py", "strangers = [link for link in links_in(line) if link_key(link) not in self.links]", "strangers = []", "evidence"),
    (SRC + "evidence.py", "not strangers and not names &", "not strangers or not names &", "evidence"),
    (SRC + "evidence.py", "line.translate(DASHES)", "line", "evidence"),
    (SRC + "evidence.py", 'name + "b"', "name", "evidence"),
    (SRC + "evidence.py", "& set(self.questions)", "", "evidence"),
    (SRC + "evidence.py", 'f["rating"] != "other"', 'f["rating"] == "official"', "n8n evidence"),
    (SRC + "evidence.py", "math.floor(share * 1000 + 0.5) / 1000", "round(share, 3)", "n8n"),
    (SRC + "evidence.py", '.startswith(("http://", "https://"))', '.startswith("")', "evidence"),
    (SRC + "evidence.py", "- ids(self.kept))\n        return plan", ")\n        return plan", "evidence"),
    # the last section of the plan
    (SRC + "report.py", '.removesuffix(".0")', "", "report"),
    (SRC + "report.py", 'f"{share * 100:.1f}"', 'f"{share * 100:.0f}"', "report"),
    (SRC + "report.py", "while found :=", "if found :=", "report n8n"),
    (SRC + "report.py", '(plan[found.end() + after.start():] if after else "")', '""', "report"),
    (SRC + "report.py", "'met' if met else 'missed'", "'met'", "report"),
    (SRC + "report.py", 'if n["made_up_links"]:', "if False:", "report"),
    # the way through the steps
    (SRC + "flow.py", "self.review.enough or self.review.rounds > 1", "True", "flow"),
    (SRC + "flow.py", "self.review.enough or self.review.rounds > 1", "self.review.rounds > 1", "flow"),
    (SRC + "flow.py", "if not numbers:", "if False:", "flow"),
    (SRC + "flow.py", "self.review.check_plan(report.without_own_verdict(plan))", "report.without_own_verdict(plan)", "flow"),
    (SRC + "flow.py", "self.review.check_plan(report.without_own_verdict(plan))", "self.review.check_plan(plan)", "flow"),
    (SRC + "flow.py", "prompts.analysis(self.review.as_text())", 'prompts.analysis((self.folder / "02-research.md").read_text())', "flow"),
    # searching and reading
    (SRC + "web.py", "if (words, count) in self._searches:", "if False:", "web"),
    (SRC + "web.py", "max(1, min(int(count), 10))", "int(count)", "web"),
    (SRC + "web.py", "words.split()[:10]", "words.split()", "web"),
    (SRC + "web.py", "max_workers=12", "max_workers=1", "web"),
    (SRC + "web.py", "if error and", "if False and", "web"),
    (SRC + "web.py", '"returned any results" not in error', "True", "web"),
    (SRC + "web.py", "({type(problem).__name__})", "({problem})", "web"),
    (SRC + "web.py", '") from None', '") from problem', "web"),
    (SRC + "web.py", "if not ipaddress.ip_address(found[4][0].split(\"%\")[0]).is_global:", "if False:", "web"),
    (SRC + "web.py", "allow_redirects=False", "allow_redirects=True", "web"),
    (SRC + "web.py", 'place.scheme not in ("http", "https") or', "", "web"),
    (SRC + "web.py", 'if not kind.startswith("text/") and "html" not in kind:', "if False:", "web"),
    (SRC + "web.py", 'host.endswith("." + site)', "host.endswith(site)", "web"),
    (SRC + "web.py", "PUBLIC.search(host)", "PUBLIC.search(link)", "web"),
    (SRC + "web.py", "self.links[link_key(result[\"link\"])] = result[\"rating\"]", "pass", "web"),
    # the search server
    (SRC + "server.py", "if not hmac.compare_digest(sent, self.key):", "if False:", "server"),
    (SRC + "server.py", 'f"Bearer {key}".encode()', "key.encode()", "server"),
    (SRC + "server.py", "if not key:", "if False:", "server"),
    (SRC + "server.py", "for name in competitors[:8]})", "for name in competitors})", "server"),
    (SRC + "server.py", "link_key(link) in web.links", "True", "server"),
    # the model and the settings
    (SRC + "team.py", '{"effort": self.effort}', '{"effort": "high"}', "team"),
    (SRC + "team.py", '{"reasoning_effort": "low"} if "gpt-oss" in model.lower() else {}', "{}", "team"),
    (SRC + "team.py", "if not text:", "if False:", "team"),
    (SRC + "team.py", "max_retry_limit=0 if self.local else 2,", "", "team"),
    (SRC + "team.py", "if self.local else \"\"", "", "team"),
    (SRC + "team.py", 'if name == "researcher" else None', "", "team"),
    (SRC + "settings.py", '.strip() or default', " or default", "team"),
    # the commands
    (SRC + "cli.py", 'not in ("y", "yes")', 'in ("n", "no")', "cli"),
    (SRC + "cli.py", 'if settings.provider == "claude" and not args.yes:', "if False:", "cli"),
    (SRC + "cli.py", 'if (folder / "receipts.jsonl").exists():', "if False:", "cli"),
    (SRC + "cli.py", "    settings = ready()\n    print", "    settings = Settings.load()\n    print", "cli"),
    (SRC + "cli.py", "and code not in (401, 403, 429)", "", "cli"),
    (SRC + "demo.py", "    if strange:", "    if False:", "cli"),
    # the n8n version
    (NODES + "check.js", ">= 0.9", ">= 0.6", "n8n"),
    (NODES + "check.js", "links[linkKey(f.link)] || null", "links[f.link] || null", "n8n"),
    (NODES + "check.js", "taken.has(id)", "false", "n8n"),
    (NODES + "shared.js", "return !strangers.length &&", "return", "n8n"),
    (NODES + "shared.js", r"[\u2010-\u2015\u2212]", r"[\u2212]", "n8n"),
    (NODES + "finish.js", "plan = clean(plan, research.links, madeUp);", "", "n8n"),
    (NODES + "finish.js", "for (let found = plan.match(verdict); found;", "for (let found = null; found;", "n8n"),
]


def noticed(rule):
    file, line, broken, tests = rule
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        copy = Path(folder)
        for part in ("src", "tests", "n8n", "briefs"):
            shutil.copytree(ROOT / part, copy / part, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(ROOT / "pyproject.toml", copy)
        text = (copy / file).read_text(encoding="utf-8")
        if line not in text:
            return f"not found any more: {line}"
        (copy / file).write_text(text.replace(line, broken), encoding="utf-8")
        env = {**os.environ, "PYTHONPATH": str(copy / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        if file.startswith("n8n"):       # the nodes only count once they are in the workflow
            subprocess.run([sys.executable, "n8n/sync.py"], cwd=copy, env=env, capture_output=True, check=True)
        run = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                              *[f"tests/test_{name}.py" for name in tests.split()]], cwd=copy, env=env, capture_output=True, text=True)
        return True if run.returncode == 1 else f"nobody noticed (pytest ended with {run.returncode})"


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        results = list(pool.map(noticed, RULES))
    for (file, line, broken, _), result in zip(RULES, results):
        if result is not True:
            print(f"{file}: {result}\n    {line}\n    {broken}")
    print(f"{sum(r is True for r in results)} of {len(RULES)} broken rules were noticed.")
    sys.exit(any(r is not True for r in results))
