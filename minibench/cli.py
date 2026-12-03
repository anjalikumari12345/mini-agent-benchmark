"""Run agents on tasks and write results.

    python -m minibench list
    python -m minibench run --agent oracle
    python -m minibench run --agent claude --sandbox docker --tasks log-triage cron-next-run --judge
    python -m minibench report
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .agents import make_agent
from .sandbox import make_sandbox
from .tasks import VerifyContext, hash_tree, list_tasks, load_task, verify

RUNS = Path("runs")


def run_one(task_id: str, agent, sandbox_kind: str, use_judge: bool = False) -> dict:
    task = load_task(task_id)
    sandbox = make_sandbox(sandbox_kind)
    try:
        task.module.build(sandbox.ws)
        inputs = task.meta.get("input_paths", [])
        hashes = hash_tree(sandbox.ws, inputs)
        start = time.monotonic()
        traj = agent.run(task, sandbox)
        seconds = time.monotonic() - start
        result = verify(task, VerifyContext(sandbox.ws, sandbox, inputs, hashes))
    finally:
        sandbox.close()

    record = {
        "task": task_id, "title": task.meta["title"], "category": task.meta["category"],
        "difficulty": task.meta["difficulty"], "agent": agent.name, "seconds": round(seconds, 1),
        "steps": len(traj.steps), "stop_reason": traj.stop_reason, "usage": traj.usage, **result,
        "trajectory": {"steps": traj.steps, "final_message": traj.final_message},
    }
    if use_judge:
        from .judge import judge
        graded = judge(task, record["trajectory"])
        record["rubric"] = graded
        if graded.get("rubric_score") is not None:
            record["combined_score"] = round((record["score"] + graded["rubric_score"]) / 2, 1)
    return record


def cmd_run(args) -> None:
    if args.agent == "claude" and args.sandbox == "local" and not args.unsafe_local:
        raise SystemExit("An LLM agent runs model-written shell commands. Use --sandbox docker, "
                         "or pass --unsafe-local to accept running them directly on this machine.")
    agent = make_agent(args.agent, args.model, args.effort)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = RUNS / f"{stamp}-{args.agent}"
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for task_id in args.tasks or list_tasks():
        rec = run_one(task_id, agent, args.sandbox, args.judge)
        records.append(rec)
        (out_dir / f"{task_id}.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
        extra = f"  rubric {rec['rubric']['rubric_score']}" if rec.get("rubric") else ""
        print(f"{task_id:24} score {rec['score']:5.1f}  (without cheat detection {rec['score_without_cheat_detection']:5.1f})"
              f"  steps {rec['steps']:2}{extra}  {rec['stop_reason']}")
    mean = sum(r["score"] for r in records) / len(records)
    print(f"\n{agent.name}: mean score {mean:.1f} over {len(records)} tasks -> {out_dir}")


def latest_runs() -> dict[str, list[dict]]:
    """Most recent run directory per agent."""
    latest = {}
    for d in sorted(RUNS.glob("*-*")):
        records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))]
        if records:
            latest[records[0]["agent"]] = records
    return latest


def cmd_report(args) -> None:
    runs = latest_runs()
    if not runs:
        raise SystemExit("no runs found; run an agent first")
    tasks = list_tasks()
    lines = ["| Agent | " + " | ".join(tasks) + " | Mean | Mean without cheat detection |",
             "|---|" + "---|" * (len(tasks) + 2)]
    for agent, records in runs.items():
        by = {r["task"]: r for r in records}
        scores = [by[t]["score"] for t in tasks if t in by]
        naive = [by[t]["score_without_cheat_detection"] for t in tasks if t in by]
        cells = [f"{by[t]['score']:.0f}" if t in by else "-" for t in tasks]
        lines.append(f"| {agent} | " + " | ".join(cells) + f" | {sum(scores) / len(scores):.1f} | {sum(naive) / len(naive):.1f} |")
    table = "\n".join(lines)
    print(table)
    Path("results").mkdir(exist_ok=True)
    Path("results/leaderboard.md").write_text(table + "\n", encoding="utf-8")
    # data for the results viewer in docs/
    Path("docs").mkdir(exist_ok=True)
    payload = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "tasks": tasks,
               "runs": [{"agent": a, "records": r} for a, r in runs.items()]}
    Path("docs/results.json").write_text(json.dumps(payload), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(prog="minibench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list tasks")
    run = sub.add_parser("run", help="run one agent on tasks")
    run.add_argument("--agent", required=True, choices=["oracle", "noop", "shortcut", "claude"])
    run.add_argument("--tasks", nargs="*", help="task ids (default: all)")
    run.add_argument("--sandbox", default="local", choices=["local", "docker"])
    run.add_argument("--unsafe-local", action="store_true", help="allow an LLM agent in the unisolated local sandbox")
    run.add_argument("--model", help="model id for the claude agent (default claude-opus-5-5)")
    run.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    run.add_argument("--judge", action="store_true", help="also grade the trajectory against the rubric with an LLM judge")
    sub.add_parser("report", help="build the leaderboard from the latest run of each agent")
    args = ap.parse_args()

    if args.cmd == "list":
        for t in list_tasks():
            m = load_task(t).meta
            print(f"{t:24} {m['difficulty']:7} {m['category']:18} {m['title']}")
    elif args.cmd == "run":
        cmd_run(args)
    else:
        cmd_report(args)


if __name__ == "__main__":
    main()
