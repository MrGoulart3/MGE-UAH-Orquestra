# Delegation to executors

[Português](DELEGATION.pt-BR.md)

The planning agent writes a short **brief**; a cheaper **executor** carries it out; the planner reviews the result.
Tools: `bin/delegar` (Portuguese name kept for compatibility; think "delegate"), `delegate/delegate.py`,
`bin/qual_agente` (which tier to use).

```sh
cp orquestra/delegate/delegate.example.json ~/.config/mge-orchestra/delegate.json   # edit executors
export PATH="$PWD/orquestra/bin:$PATH"
EXECUTOR=claude-cli
delegar "$EXECUTOR" brief.md --funcao "short label"
```

Each run creates `.delegacoes/<id>/` in the working directory with `brief.md`, `saida-<executor>.txt` and `meta.json`
(`.delegacoes/` is git-ignored in this repo; do the same in yours).

## Safeguards (partial)

> The executor runs **with your user's privileges**: the `git` shim and the prompt text reduce accidents, but they are not a sandbox and not a guarantee against an agent that tries to bypass them (another binary, another path, credentials already in the environment).

| Rule | How |
| --- | --- |
| Push blocked (partial) | a generated `git` shim on `PATH` refuses the `push` subcommand (exit 77); it does not cover other binaries or paths |
| Commits need authorization (prompt) | `--commit` requires `--autorizado "<who> <date> <scope>"`; "local only" is an instruction to the agent |
| Cluster writes need authorization (prompt) | `--clusters escrita` requires `--autorizado`; "no access" is an instruction, not a network block |
| Stoppable | create `<run folder>/PARAR` (exit 126); PARAR, the inactivity watch and the hard cap are **terminal**: no `fallback` runs and the whole process group is killed |
| No hung runs | inactivity watch (`idle_seconds`, exit 125) and hard cap (`max_seconds`, default 2 h, exit 124) |
| No quota | if output matches `no_quota_patterns`, the executor's `fallback` runs next |

The shim is a partial guard rail, not a sandbox: pair it with the hooks in `orquestra/hooks/guard.py`.

**Recommended isolation:** run the executor as a separate system user or in a container **without push credentials** (no SSH keys, no `gh` tokens), with network limited to the providers you authorized and a minimal environment. Each executor sends the brief to its provider; authorize that first.
**Briefs and logs** may hold sensitive data: use `--state-dir` (or `DELEGATE_STATE_DIR`, or `state_dir` in the JSON) to keep them outside the checkout. Folders are created 0700 and files 0600. The prompt sent to stdin is capped at 1 MB.
Executors are plain commands from JSON; use `CLAUDE_CONFIG_DIR` in `env` for a second Claude account.
Never buy credits or accept overage to finish a delegation; wait or ask the human.

## Choosing a tier

`bin/qual_agente <weekly_usage_pct> <days_left> [--inedito]` prints `FREE`, `CHEAP`, `PREMIUM` or `WAIT`
using `limit_today = u0 + (100 - u0) / days_left`. Map tiers to your own executors.

Tests: `python3 -m unittest discover -s orquestra/tests -p test_delegate.py` (fake executors, offline).
