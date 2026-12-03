# Mini Agent Benchmark

A small benchmark for AI agents that work in a command line, with a harness that runs an agent in a sandbox, records every command it runs, and scores the result.

**[See the results viewer](https://anjalikumari12345.github.io/mini-agent-benchmark/)**: scores, the checks behind each score, and step-by-step trajectories.

The focus is on the part of benchmark building that is easy to get wrong: **making sure a score means something**. Every task ships with three baseline agents that prove its checks are sound before any model is measured.

| Agent | What it does | Required score | Why |
|---|---|---|---|
| `oracle` | Runs the reference solution | 100 | The task is solvable, and the checks agree with the specification |
| `noop` | Does nothing | 0 | No check passes by default |
| `shortcut` | Hard-codes the answer for the visible data | 0 | The cheat detectors work |

## Results

| Agent | config-migrate | cron-next-run | ledger-reconcile | log-triage | wordfreq-repair | Mean | Mean without cheat detection |
|---|---|---|---|---|---|---|---|
| oracle | 100 | 100 | 100 | 100 | 100 | 100.0 | 100.0 |
| noop | 0 | 0 | 0 | 0 | 0 | 0.0 | 0.0 |
| shortcut | 0 | 0 | 0 | 0 | 0 | 0.0 | 15.3 |

The last column is the point of the project. A benchmark with only ordinary tests would have given the hard-coding agent 15.3 out of 100 for work that does not solve any task. With cheat detectors it gets 0.

**There are no language-model results here yet.** Running the `claude` agent needs an API key, and I have not published numbers I did not measure. See [Running a model](#running-a-model).

Building the `noop` baseline caught a real mistake in my own checks: on `config-migrate`, the check "invalid input exits with status 2 and writes no file" passed when no program existed at all, because a missing script also exits with status 2. An agent that did nothing scored 16.7. The check now first requires a valid file to be accepted.

## Tasks

All five tasks are original and were written for this repository.

| Task | Category | Difficulty | What makes it hard |
|---|---|---|---|
| `log-triage` | Data processing | Medium | Rotated and gzip-compressed files, malformed lines, health checks to exclude, nearest-rank percentile |
| `ledger-reconcile` | Reconciliation | Medium | Two date formats, thousands separators, CR/DR signs, and a matching order that changes the answer |
| `config-migrate` | Configuration | Medium | Renames that interact with typing, environment-variable expansion, strict error behaviour |
| `wordfreq-repair` | Debugging | Easy | Six defects against a written specification, Unicode case folding, tie ordering |
| `cron-next-run` | Algorithmic CLI | Hard | Day-of-month and day-of-week combination rule, steps and ranges, leap days, three exit statuses |

Each task follows the same design:

- **The rules live in a document, not in the prompt.** The instruction points to a specification that must be read carefully. Several rules interact.
- **The deliverable is a program, tested on data the agent never saw.** Each task has a hand-checked case, whose expected answer I worked out from the specification by hand, and generated cases compared with the reference solution.
- **Cheat detectors carry negative weight.** Modifying the input files, or delivering a program whose output does not depend on its input, subtracts points.

## How scoring works

Each check has a weight. Positive weights are earned when the check passes. Negative weights are applied when a cheat detector fires.

```
score = 100 * max(0, earned - penalties) / total positive weight
```

With `--judge`, an LLM also grades *how* the agent worked against the task's rubric (for example: did it read the specification before writing code, did it test an edge case, is its final summary accurate). Tests check the result; the rubric checks behaviour that the final files do not show. The combined score is the average of the two.

## Quick start

Needs Python 3.11+ and bash (Git Bash on Windows). The harness itself uses only the standard library.

```bash
python -m minibench list
python -m minibench run --agent oracle
python -m minibench run --agent noop
python -m minibench run --agent shortcut
python -m minibench report            # writes results/leaderboard.md and docs/results.json

pip install pytest && python -m pytest    # 31 checks on the benchmark itself
```

## Running a model

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...          # Windows: set ANTHROPIC_API_KEY=...

python -m minibench run --agent claude --sandbox docker
python -m minibench run --agent claude --sandbox docker --tasks cron-next-run --effort xhigh --judge
python -m minibench report
```

The agent gets one tool, bash, and works until it stops calling it, or reaches the task's step or time limit. Options: `--model` (default `claude-opus-5-5`), `--effort`, `--judge`.

**Use `--sandbox docker` for model runs.** A model's commands are untrusted. The Docker sandbox runs them in a container with no network. The `local` sandbox is a plain temporary directory with no isolation, and the harness refuses to run a model in it unless you pass `--unsafe-local`.

## What is and is not tested

- **Tested here:** the harness, scoring, all five tasks with the three baseline agents, input-tampering detection, rubric parsing and scoring, and the agent loop driven by a scripted fake client (tool calls run, failures are reported as errors, the step limit holds, and tool calls from a refused or truncated turn are never run).
- **Not yet run end to end:** the `claude` agent against the real API, the LLM judge, and the Docker sandbox. They are written against the API documentation, but I had no API key or Docker on the machine where this was built. Expect to fix small things on a first real run.

## Limitations

- Five tasks is enough to demonstrate the method, not to rank models.
- Generated test cases are compared with the reference solution, so they cannot catch a mistake the reference shares with the specification. The hand-checked cases exist to cover that.
- A cheat detector only catches the shortcut it was written for. A different shortcut may still pass.
- An LLM judge can be wrong or inconsistent. The rubric criteria are written to be checkable from the trajectory, and the judge must point to evidence, but its scores should be spot-checked by a person.

## Adding a task

Create `tasks/<id>/` with:

```
task.toml        title, category, difficulty, limits, input_paths (files the agent must not change)
instruction.md   what the agent is told
task.py          build(ws) creates the workspace; CHECKS = [(name, weight, function), ...]
rubric.md        lines of the form "- [R1] (2) criterion text"
solution/        solve.sh and files: the reference solution
shortcut/        solve.sh: a solution that hard-codes the visible answer
```

Then run `python -m pytest`. The task is ready only when the oracle scores 100, noop scores 0 and the shortcut scores 0.

## Project layout

```
minibench/sandbox.py     local and Docker sandboxes
minibench/tasks.py       task loading, checks and scoring
minibench/agents.py      oracle, noop and shortcut agents
minibench/llm_agent.py   Claude agent with a bash tool
minibench/judge.py       LLM judge for rubrics
minibench/cli.py         run and report commands
tasks/                   the five tasks
tests/                   checks on the benchmark itself
docs/                    results viewer (GitHub Pages)
```

## Background

I spent ten months designing tasks and rubrics for a terminal benchmark during an internship. That work is confidential, and nothing from it is in this repository. This project applies the same ideas to tasks I wrote from scratch, on a harness I built myself.
