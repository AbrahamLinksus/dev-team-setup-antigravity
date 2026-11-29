# dev-team-setup for Antigravity

`/devteam` for Google Antigravity: it interviews you into a spec, designs the system, picks a team of
subagents (software, AI/ML, data science), builds task by task with your approval at each step, and
hands over as-built docs.

This is the Antigravity port of [dev-team-setup](https://github.com/AbrahamLinksus/dev-team-setup)
(Claude Code). It is generated from that repo by `tools/port_antigravity.py`.

## Install

```sh
agy plugin install https://github.com/<owner>/<this-repo>
```

or, inside the TUI: `/plugin install <path-to-a-local-clone>`. Then start a session and type:

```
/devteam a habit tracker I can use on my phone
```

`/devteam resume <repo>` continues an interrupted build. `/setup-project` still works as the old name.

## What differs from the Claude Code version

| | Claude Code | Antigravity |
|---|---|---|
| Settings (name, approval mode, cost mode) | install-time form | asked once at intake, saved in STATE.md |
| Model per agent | per spawn (`model:`) | fixed tier per agent file (`pro` = former Opus, `flash` = Sonnet) |
| Scope guard (PreToolUse hook) | blocks out-of-scope writes live | **not ported**: `taskgit.sh scope` reverts out-of-scope files after every agent step |
| Cost line and budget cap | read from session logs | `Cost: not tracked on Antigravity`; no cap |
| Phone delivery (push, files) | SendUserFile / PushNotification | card file + image paths in the reply |
| Agent tool allowlists | per agent | none (all tools); scope enforced as above |

Not verified against a live Antigravity session yet: how `invoke_subagent` resolves the plugin's agent
names, and whether subagents can start subagents (if not, the task-runner returns `NO NESTING` and
the Orchestrator runs the steps itself, which the skill already handles).

## Regenerate

```sh
python3 tools/port_antigravity.py <path-to-dev-team-setup> <output-dir>
```
