"""Agents. Each one works in a sandbox and returns a trajectory.

oracle   - runs the task's reference solution. Must score 100: proves the task is solvable.
noop     - does nothing. Must score 0: proves the checks do not pass by default.
shortcut - runs a deliberately cheating solution that hard-codes the visible answer.
           Must score near 0: proves the cheat detectors work.
claude   - a real LLM agent with a bash tool (see llm_agent.py).
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field


@dataclass
class Trajectory:
    agent: str
    steps: list[dict] = field(default_factory=list)
    final_message: str = ""
    stop_reason: str = "completed"
    usage: dict = field(default_factory=dict)

    def record(self, command: str, result) -> None:
        self.steps.append({"step": len(self.steps) + 1, "command": command, "output": result.output,
                           "exit_code": result.code, "seconds": round(result.seconds, 2)})


class ScriptedAgent:
    """Copies a directory from the task into the workspace and runs its solve.sh."""

    def __init__(self, name: str, folder: str):
        self.name, self.folder = name, folder

    def run(self, task, sandbox) -> Trajectory:
        traj = Trajectory(self.name)
        source = task.dir / self.folder
        if not (source / "solve.sh").exists():
            traj.stop_reason = f"task has no {self.folder}/solve.sh"
            return traj
        staged = sandbox.ws / f".{self.folder}"
        shutil.copytree(source, staged)
        # The shortcut "knows" the visible answer: it may use the reference solution
        # to compute it, and then hard-codes that answer into what it delivers.
        reference = sandbox.ws / ".reference"
        if self.folder != "solution":
            shutil.copytree(task.dir / "solution", reference)
        command = f"bash .{self.folder}/solve.sh"
        traj.record(command, sandbox.run(command, timeout=task.timeout))
        shutil.rmtree(staged, ignore_errors=True)
        shutil.rmtree(reference, ignore_errors=True)
        return traj


class NoopAgent:
    name = "noop"

    def run(self, task, sandbox) -> Trajectory:
        return Trajectory(self.name, final_message="(did nothing)")


def make_agent(name: str, model: str | None = None, effort: str = "high"):
    if name == "oracle":
        return ScriptedAgent("oracle", "solution")
    if name == "shortcut":
        return ScriptedAgent("shortcut", "shortcut")
    if name == "noop":
        return NoopAgent()
    if name == "claude":
        from .llm_agent import ClaudeAgent
        return ClaudeAgent(model or "claude-opus-5-5", effort)
    raise ValueError(f"unknown agent {name!r}")
