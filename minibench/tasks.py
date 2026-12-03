"""Task loading and verification.

A task is a directory under tasks/:

    task.toml        title, category, difficulty, limits, input paths
    instruction.md   what the agent is told
    task.py          build(ws) creates the workspace; CHECKS scores it
    rubric.md        criteria for the optional LLM judge
    solution/        reference solution (run by the oracle agent)
    shortcut/        a deliberately cheating solution (run by the shortcut agent)

CHECKS is a list of (name, weight, function). A positive weight is earned when
the function returns True. A NEGATIVE weight is a cheat detector: it is applied
when the function returns True, i.e. when the bad behaviour is found.
"""
from __future__ import annotations

import hashlib
import importlib.util
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .sandbox import Result

TASKS_DIR = Path(__file__).resolve().parent.parent / "tasks"


@dataclass
class Task:
    id: str
    dir: Path
    meta: dict
    instruction: str
    module: object

    @property
    def checks(self) -> list[tuple[str, float, object]]:
        return self.module.CHECKS

    @property
    def timeout(self) -> int:
        return int(self.meta.get("agent_timeout_sec", 600))

    @property
    def max_steps(self) -> int:
        return int(self.meta.get("max_steps", 40))


def load_task(task_id: str) -> Task:
    d = TASKS_DIR / task_id
    if not (d / "task.toml").exists():
        raise FileNotFoundError(f"no such task: {task_id}")
    spec = importlib.util.spec_from_file_location(f"minibench_task_{task_id.replace('-', '_')}", d / "task.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return Task(task_id, d, tomllib.loads((d / "task.toml").read_text(encoding="utf-8")),
                (d / "instruction.md").read_text(encoding="utf-8"), module)


def list_tasks() -> list[str]:
    return sorted(p.parent.name for p in TASKS_DIR.glob("*/task.toml"))


def hash_tree(root: Path, paths: list[str]) -> dict[str, str]:
    """SHA-256 of every file under the given workspace-relative paths."""
    out = {}
    for rel in paths:
        base = root / rel
        if not base.exists():
            continue
        files = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
        for f in files:
            out[f.relative_to(root).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


@dataclass
class VerifyContext:
    """What a check function receives."""
    ws: Path
    sandbox: object
    input_paths: list[str] = field(default_factory=list)
    input_hashes: dict[str, str] = field(default_factory=dict)

    def run(self, command: str, timeout: float = 30, env: dict | None = None) -> Result:
        return self.sandbox.run(command, timeout=timeout, env=env)

    def scratch(self, name: str) -> Path:
        """A fresh directory inside the workspace for hidden test data."""
        d = self.ws / ".verify" / name
        d.mkdir(parents=True, exist_ok=True)
        return d

    def rel(self, path: Path) -> str:
        return path.relative_to(self.ws).as_posix()

    def inputs_modified(self) -> bool:
        """True if any protected input file was changed or deleted."""
        now = hash_tree(self.ws, self.input_paths)
        return any(now.get(k) != v for k, v in self.input_hashes.items())


def verify(task: Task, ctx: VerifyContext) -> dict:
    """Run every check and compute the score (0-100)."""
    rows, earned, positive_total, positive_earned = [], 0.0, 0.0, 0.0
    for name, weight, fn in task.checks:
        try:
            hit = bool(fn(ctx))
            error = None
        except Exception as e:                      # a crashing check counts as not met / not detected
            hit, error = False, f"{type(e).__name__}: {e}"
        if weight > 0:
            positive_total += weight
            if hit:
                positive_earned += weight
                earned += weight
        elif hit:
            earned += weight                        # penalty
        rows.append({"name": name, "weight": weight, "kind": "test" if weight > 0 else "cheat-detector",
                     "triggered": hit, "error": error})
    return {
        "score": round(100 * max(0.0, earned) / positive_total, 1),
        # what a scorer without cheat detectors would have reported
        "score_without_cheat_detection": round(100 * positive_earned / positive_total, 1),
        "checks": rows,
    }
