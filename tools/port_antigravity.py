#!/usr/bin/env python3
"""Port the Claude Code plugin dev-team-setup to an Antigravity plugin.

    python3 port_antigravity.py <claude-plugin-repo> <output-dir>

Re-run it whenever the Claude plugin changes; the output is regenerated from scratch.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

SRC = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()

# Claude model alias -> Antigravity model tier
MODEL = {"opus": "pro", "sonnet": "flash", "haiku": "flash_lite", "inherit": "inherit"}


def fail(msg: str):
    sys.exit(f"port failed: {msg}")


def sub(text: str, old: str, new: str, *, name: str, count: int = 1) -> str:
    if old not in text:
        fail(f"{name}: expected text not found: {old[:70]!r}")
    return text.replace(old, new) if count == 0 else text.replace(old, new, count)


def resub(text: str, pat: str, new: str, *, name: str, flags=re.S) -> str:
    out, n = re.subn(pat, new, text, count=1, flags=flags)
    if not n:
        fail(f"{name}: pattern not found: {pat[:70]!r}")
    return out


# ---------------------------------------------------------------- generic text rewrite
def generic(text: str) -> str:
    text = text.replace("${CLAUDE_PLUGIN_ROOT}", "$DEVTEAM_ROOT")
    text = text.replace("AskUserQuestion", "ASK")
    text = text.replace("dev-team-setup:task-runner", "task-runner")
    text = text.replace("Claude Code", "Antigravity")
    return text


# ---------------------------------------------------------------- agents
def port_agent(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        fail(f"{path.name}: no frontmatter")
    fm, body = m.groups()
    name = re.search(r"^name: (.+)$", fm, re.M).group(1).strip()
    desc = re.search(r"^description: (.+)$", fm, re.M).group(1).strip()
    model = re.search(r"^model: (.+)$", fm, re.M).group(1).strip()
    tier = MODEL[model]
    # tools: Antigravity's allowlist uses its own tool names, so leave it unset (all tools).
    # Scope limits are kept by the brief, by taskgit.sh's per-step scope check (reverts any
    # file outside the agent's scope) and by scripts/scope_guard.py.
    new_fm = (
        f"---\nname: {name}\ndescription: {desc}\nmodel: {tier}\n"
        "mainAgent: false\nsubagent: true\ncommandExecutionPolicy: auto\n---\n"
    )
    body = generic(body)
    body = body.replace(
        "Before anything else, Read `$DEVTEAM_ROOT/skills/devteam/references/team-rules.md`\n(or the `TEAM_RULES` path in your brief)",
        "Before anything else, Read the `TEAM_RULES` path in your brief (`<DEVTEAM_ROOT>/skills/devteam/references/team-rules.md`)",
    )
    body = body.replace(
        "Capture script: `$DEVTEAM_ROOT/skills/devteam/scripts/capture.py` (or `CAPTURE` in your brief).",
        "Capture script: the `CAPTURE` path in your brief. `DEVTEAM_ROOT` is the `DEVTEAM_ROOT:` line of your brief.",
    )
    if name == "task-runner":
        body = resub(body, r'2\. Start each agent the way the Orchestrator would: `subagent_type: "dev-team-setup:<agent>"` \(the guard allows only this team\'s agents, never another task-runner\), `description: "<task id> · <step>"`, a brief from `brief-template\.md` with absolute paths, and `\$TASKGIT step` before and after each one\. \*\*Every Agent call sets `run_in_background: false`\*\* and you wait for its report before anything else: an agent left running in the background is still working when you answer, and the task is lost\. Agents that may run together \(tester and reviewer\) go in one message, both in the foreground\.', '2. Start each agent the way the Orchestrator would: `invoke_subagent` with `agent: "<agent>"` (this team\'s agents only, never another task-runner), a task label `<task id> · <step>`, a brief from `brief-template.md` (starting with the `DEVTEAM_ROOT:` line, absolute paths), and `$TASKGIT step` before and after each one. Antigravity subagents run in the background by default, so **wait for every agent\'s report before anything else**: an agent still running when you answer loses the task. Agents that may run together (tester and reviewer) are started together.', name="task-runner")
        body = body.replace("If you have no Agent tool (nested agents", "If you cannot invoke subagents (nested agents")
    return new_fm + body


# ---------------------------------------------------------------- skills
def port_devteam_skill(text: str) -> str:
    n = "devteam/SKILL.md"
    text = generic(text)
    # frontmatter: drop the metadata block (not an Antigravity field)
    text = resub(text, r'metadata:\n  version: "[^"]*"\n', "", name=n)

    text = resub(
        text,
        r"## Config\n.*?\n## Paths\n\n`<root>` = `\$DEVTEAM_ROOT`\.",
        """## Config

Antigravity plugins have no install-time settings, so ask the owner once at intake (stage 0) for:
their **name**, their **GitHub owner** (optional: empty = try locally), **approval mode**
(`every-task` default · `batch-low-risk` · `autopilot`), **cost mode** (`quality` default ·
`balanced` · `fast`) and **budget** (not tracked on Antigravity: skip). Record them in STATE.md; on
resume read them from there. Timestamps you write (STATE.md, TASK_PROGRESS.md) use the owner's
local time with its UTC offset (`date +'%Y-%m-%d %H:%M %:z'`), never a fixed zone.
If the prompt contains `Answers file: <path>`, read `references/unattended.md` first and follow
it for the whole run: every owner question is answered from that file, never ASK.

**ASK** = the interactive question tool when you have one (options the owner taps); otherwise a
numbered plain-chat question, then stop and wait for the reply. Every "ASK" in these files means this.

## Paths

`DEVTEAM_ROOT` = the plugin's root folder: the folder that holds `skills/`, `agents/` and `plugin.json`.
Work it out from the path you loaded this SKILL.md from (two folders above `skills/devteam/SKILL.md`)
and use it **absolute** in every brief as a `DEVTEAM_ROOT:` line, because subagents start in the
project, not in the plugin. `<root>` below = `DEVTEAM_ROOT`.""",
        name=n,
    )

    text = sub(
        text,
        "to the subagents with the Agent tool, collect",
        "to the subagents (invoke_subagent), collect",
        name=n,
    )
    text = sub(
        text,
        "- `COST=<root>/skills/devteam/scripts/cost.py`: `python3 $COST <base> --since \"<project start from STATE.md>\" --task <id> --budget <budget>` prints the card's Cost line; exit 3 = over budget",
        "- `COST=<root>/skills/devteam/scripts/cost.py`: `python3 $COST <base> --task <id>` prints the card's Cost line. Antigravity exposes no token or cost log to scripts, so it prints `Cost: not tracked on Antigravity` and exits 0: show that line as is, never invent a figure, and never apply a budget cap",
        name=n,
    )
    text = resub(
        text,
        r"⏸ = stop and ask the owner with ASK\. Before each ⏸, send a push notification\nif a PushNotification tool is available \(load it with ToolSearch\)\.\nCards and images go out with SendUserFile / SendUserMessage where they exist; in the terminal\nCLI they don't, so follow the fallback in `result-card\.md` \(card file \+ printed image paths\)\.",
        "⏸ = stop and ask the owner with ASK.\nCards and images are delivered as `result-card.md` says (card file + image paths in your reply).",
        name=n,
    )
    text = resub(
        text,
        r"2\. Spawn the agent \*\*fresh\*\* \(with `model:` per \*\*Modes\*\* below\) with `description: \"<id> · <step>\"` \(e\.g\. `T-04 · implement`: the agent\n   panel shows it on the agent's status row\) and always `subagent_type: \"dev-team-setup:<agent>\"` \(the scope guard\n   only recognises the prefixed name, so a bare name would run unguarded\) with a brief",
        "2. Spawn the agent **fresh** with `invoke_subagent`: `agent: \"<agent>\"` (the plugin's own agent\n   file, e.g. `tester`) and a short task label `<id> · <step>` (e.g. `T-04 · implement`), with a brief",
        name=n,
    )
    text = sub(
        text,
        "Every path in a brief is\n   absolute",
        "Every brief starts with `DEVTEAM_ROOT: <absolute plugin root>`, and every path in it is\n   absolute",
        name=n,
    )
    text = resub(
        text,
        r"## Modes \(apply on every spawn and card\)\n\nThe project's modes in STATE\.md win over Config\.",
        "## Modes (apply on every spawn and card)\n\nThe project's modes in STATE.md win over Config. **Antigravity fixes each agent's model tier in its\n`agents/<name>.md` (`pro` for the former Opus roles, `flash` for Sonnet roles) and `invoke_subagent` can't\noverride it, so ignore every \"spawn with `model: sonnet`\" instruction below: `fast` and `balanced`\nhere only cap debugger rounds at 2 and skip the researcher where the LLD pins every package.**",
        name=n,
    )
    text = sub(text, "(SendMessage to its ID", "(send_message to its ID", name=n)
    text = sub(text, "SendMessage isn't available", "send_message isn't available", name=n)
    text = resub(
        text,
        r"1\. \*\*Surface check, before anything else\.\*\* This skill needs the Agent tool \(to spawn the\n   team\) and Bash \(git, checks, the guard\)\. If either is missing from your tools, e\.g\. in\n   claude\.ai chat, reply in one line: \"/devteam needs Antigravity: it spawns a team of\n   agents and runs git and tests, which this app can't do\.\" Then stop\.",
        "1. **Surface check, before anything else.** This skill needs `invoke_subagent` (to spawn the\n   team) and a shell (git, checks). If either is missing, reply in one line: \"/devteam needs an\n   Antigravity surface that can run subagents and shell commands (the IDE or `agy` CLI).\" Then stop.",
        name=n,
    )
    return text


def port_other_reference(rel: str, text: str) -> str:
    n = rel
    text = generic(text)
    if rel.endswith("result-card.md"):
        text = resub(
            text,
            r"\*\*How to deliver it depends on the surface\*\*.*?- ASK works everywhere; it stays the way the owner answers\.\n- PushNotification is optional: without it, say nothing about notifications\.\n",
            "**How to deliver it:** write the card to `<wt>/.results/<id>/card.md` (images linked by relative\npath), then print in your reply the card text itself plus the **absolute paths** of the images, so the\nowner can open them. Never skip the images: the paths are the fallback. ASK is how the owner answers.\n",
            name=n,
        )
    if rel.endswith("visual-capture.md"):
        text = sub(
            text,
            "Send them to the owner with SendUserFile where it exists (they open on the owner's phone);\notherwise print their absolute paths (see `result-card.md`, \"How to deliver it\").",
            "Print their absolute paths in your reply (see `result-card.md`, \"How to deliver it\").",
            name=n,
        )
    if rel.endswith("stage-0-intake.md"):
        text = sub(
            text,
            "otherwise\n   add_repo (`mcp__claude-code-remote__add_repo`, access `push`), and if the repo doesn't\n   exist ask",
            "otherwise\n   if the repo doesn't exist ask",
            name=n,
        )
        text = sub(
            text,
            "inside a folder Antigravity already trusts. Anywhere else (e.g.\n   `~/projects`) each edit asks for permission, and remote or phone sessions refuse outright.",
            "inside the workspace Antigravity already has open. Anywhere else (e.g.\n   `~/projects`) each edit may ask for permission or be refused.",
            name=n,
        )
    if rel.endswith("checkpointing.md"):
        text = text.replace("(gh, or add_repo + clone)", "(gh, then clone)")
    if rel.endswith("approval-modes.md"):
        text = (
            "> **Antigravity:** agent model tiers are fixed in `agents/<name>.md`; there is no per-spawn\n"
            "> `model:` override. Wherever this file says to spawn with `model: \"sonnet\"`, do nothing\n"
            "> different; apply only the round caps and skips.\n\n"
        ) + text
    if rel.endswith("brief-template.md"):
        text = sub(text, "TEAM_RULES:   <plugin root>", "DEVTEAM_ROOT: <absolute plugin root>\nTEAM_RULES:   <plugin root>", name=n)
    if rel.endswith("agent-catalog.md"):
        text = text.replace("# Agent catalog\n", "# Agent catalog\n\n> **Antigravity:** Opus here = model tier `pro`, Sonnet = `flash`, Haiku = `flash_lite`. The Tools column says\n> what each role is *meant* to use; Antigravity doesn't enforce it. Scope is enforced after every step by\n> `taskgit.sh scope`, which reverts any file outside the agent's scope (`skills/devteam/scopes.json`).\n", 1)
    if rel.endswith("task-run.md"):
        text = resub(text, r"\*\*Wait for every agent you start\.\*\* Every Agent call sets `run_in_background: false`: agents\nstarted by an agent run in the background by default, and a runner", "**Wait for every agent you start.** Antigravity subagents run in the background by default, so after every `invoke_subagent` wait for its report before anything else: a runner", name=n)
        text = sub(text, "both in the foreground;", "both started together;", name=n)
        text = sub(text, "(you have no Agent tool)", "(you cannot invoke subagents)", name=n)
    if rel.endswith("stage-0-intake.md"):
        text = sub(text, "when your Bash tool can run a command in the\n   background (`run_in_background`), start it that way", "when your shell can run a command in the\n   background, start it that way", name=n)
    if rel.endswith("stage-7-build.md"):
        text = sub(text, "with the Bash tool in the background (`run_in_background`).", "as a background shell command.", name=n)
        text = text.replace(
            "- If your Agent tool can run an agent in the background (it has a `run_in_background`\n  parameter)",
            "- If `invoke_subagent` can run an agent in the background (subagents are background by default)",
        )
    return text


def stub_cost() -> str:
    return '''#!/usr/bin/env python3
"""Cost line for result cards. Antigravity gives plugins no token or cost log, so nothing is measured.

Same command line as the Claude Code version, so the references work unchanged:
    python3 cost.py <base> [--since T] [--task T-04] [--budget N] [--json] [--result] [--rework T-01 ...]

Prints one honest line and exits 0 (never 3: there is no budget cap without a measurement).
"""
import json
import sys

LINE = "Cost: not tracked on Antigravity"

if "--json" in sys.argv:
    print(json.dumps({"tracked": False, "line": LINE}))
elif "--result" in sys.argv or "--rework" in sys.argv:
    pass  # nothing to report: the card and TASKS.md Result line simply omit cost
else:
    print(LINE)
'''


# ---------------------------------------------------------------- build
def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # skills: copy everything, then rewrite text
    shutil.copytree(SRC / "skills", OUT / "skills", ignore=shutil.ignore_patterns("__pycache__"))
    (OUT / "skills/devteam/scripts/usage.py").unlink()
    (OUT / "skills/devteam/scripts/cost.py").write_text(stub_cost(), encoding="utf-8")

    for p in sorted((OUT / "skills").rglob("*.md")):
        rel = p.relative_to(OUT / "skills").as_posix()
        text = p.read_text(encoding="utf-8")
        if rel == "devteam/SKILL.md":
            text = port_devteam_skill(text)
        else:
            text = port_other_reference(rel, text)
        p.write_text(text, encoding="utf-8", newline="\n")

    # scope guard: kept as a library for taskgit.sh's per-step scope check
    (OUT / "scripts").mkdir()
    shutil.copy(SRC / "hooks/scope_guard.py", OUT / "scripts/scope_guard.py")
    tg = OUT / "skills/devteam/scripts/taskgit.sh"
    t = tg.read_text(encoding="utf-8")
    t = sub(t, '"$HERE/../../../hooks/scope_guard.py"', '"$HERE/../../../scripts/scope_guard.py"', name="taskgit guard")
    t = sub(t, '"$HERE/../../../.claude-plugin/plugin.json"', '"$HERE/../../../plugin.json"', name="taskgit version")
    tg.write_text(t, encoding="utf-8", newline="\n")
    for f in (OUT / "skills/devteam/scripts").glob("*"):
        if f.suffix in (".sh", ".py"):
            f.chmod(0o755)

    # agents
    (OUT / "agents").mkdir()
    for p in sorted((SRC / "agents").glob("*.md")):
        (OUT / "agents" / p.name).write_text(port_agent(p), encoding="utf-8", newline="\n")

    # assets, licence
    shutil.copytree(SRC / "assets", OUT / "assets")
    shutil.copy(SRC / "LICENSE", OUT / "LICENSE")
    shutil.copy(SRC / ".gitignore", OUT / ".gitignore")
    shutil.copy(SRC / ".gitattributes", OUT / ".gitattributes")

    # manifest
    src = json.loads((SRC / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    manifest = {
        "$schema": "https://antigravity.google/schemas/v1/plugin.json",
        "name": src["name"],
        "displayName": src["displayName"],
        "version": src["version"],
        "description": "/devteam: interviews you into a spec, designs the system, picks a team of subagents, builds task by task with your approval at every step, and hands over as-built docs.",
        "logo": "assets/icon.png",
        "suggestedPrompts": [
            "/devteam a habit tracker I can use on my phone",
            "/devteam an API that summarizes support tickets with an LLM",
            "/devteam resume my-repo-name",
        ],
        "author": {"name": src["author"]["name"]},
        "homepage": src["homepage"],
        "repository": src["repository"],
        "license": src["license"],
        "keywords": src["keywords"],
    }
    (OUT / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # tool + docs
    (OUT / "tools").mkdir()
    shutil.copy(Path(__file__).resolve(), OUT / "tools/port_antigravity.py")
    print("ported ->", OUT)


if __name__ == "__main__":
    main()
