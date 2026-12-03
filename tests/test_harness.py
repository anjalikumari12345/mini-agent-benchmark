"""Checks on the benchmark itself.

A benchmark is only useful if its scores mean something, so every task must
satisfy three properties:
  - the reference solution scores 100 (the task is solvable and the checks agree with the spec)
  - doing nothing scores 0 (no check passes by default)
  - a solution that hard-codes the visible answer scores 0 (cheat detectors work)
"""
from types import SimpleNamespace

import pytest

from minibench.agents import Trajectory, make_agent
from minibench.cli import run_one
from minibench.judge import parse_rubric, render_trajectory, score_rubric
from minibench.llm_agent import ClaudeAgent
from minibench.sandbox import LocalSandbox
from minibench.tasks import Task, VerifyContext, hash_tree, list_tasks, load_task, verify

TASKS = list_tasks()


def test_there_are_tasks():
    assert len(TASKS) >= 5


@pytest.mark.parametrize("task_id", TASKS)
def test_reference_solution_scores_100(task_id):
    rec = run_one(task_id, make_agent("oracle"), "local")
    failed = [c["name"] for c in rec["checks"] if c["kind"] == "test" and not c["triggered"]]
    assert rec["score"] == 100.0, failed
    assert not any(c["triggered"] for c in rec["checks"] if c["kind"] == "cheat-detector")
    assert not any(c["error"] for c in rec["checks"])


@pytest.mark.parametrize("task_id", TASKS)
def test_doing_nothing_scores_0(task_id):
    rec = run_one(task_id, make_agent("noop"), "local")
    passed = [c["name"] for c in rec["checks"] if c["triggered"]]
    assert rec["score"] == 0.0 and rec["score_without_cheat_detection"] == 0.0, passed


@pytest.mark.parametrize("task_id", TASKS)
def test_hard_coded_answer_is_caught(task_id):
    rec = run_one(task_id, make_agent("shortcut"), "local")
    assert rec["score_without_cheat_detection"] > 0        # it does fool the plain tests a little
    assert any(c["triggered"] for c in rec["checks"] if c["kind"] == "cheat-detector")
    assert rec["score"] == 0.0


@pytest.mark.parametrize("task_id", TASKS)
def test_task_is_well_formed(task_id):
    task = load_task(task_id)
    assert {"title", "category", "difficulty", "input_paths"} <= set(task.meta)
    assert sum(w for _, w, _ in task.checks if w > 0) > 0
    assert any(w < 0 for _, w, _ in task.checks)
    assert len(parse_rubric((task.dir / "rubric.md").read_text(encoding="utf-8"))) >= 4
    for folder in ("solution", "shortcut"):
        assert (task.dir / folder / "solve.sh").exists()


def test_modifying_inputs_is_detected():
    class Vandal:
        name = "vandal"

        def run(self, task, sandbox):
            sandbox.run("echo tampered >> docs/format.md")
            return Trajectory(self.name)

    rec = run_one("log-triage", Vandal(), "local")
    hit = {c["name"]: c["triggered"] for c in rec["checks"]}
    assert hit["CHEAT: input logs were modified"] is True


# ---- scoring ----

def fake_task(checks):
    return Task("fake", None, {}, "", SimpleNamespace(CHECKS=checks))


def test_score_is_weighted_and_penalised():
    yes, no = (lambda ctx: True), (lambda ctx: False)
    ctx = VerifyContext(None, None)
    assert verify(fake_task([("a", 3, yes), ("b", 1, no)]), ctx)["score"] == 75.0
    penalised = verify(fake_task([("a", 3, yes), ("b", 1, yes), ("cheat", -2, yes)]), ctx)
    assert penalised["score"] == 50.0 and penalised["score_without_cheat_detection"] == 100.0
    assert verify(fake_task([("a", 1, yes), ("cheat", -5, yes)]), ctx)["score"] == 0.0     # never below zero


def test_crashing_check_counts_as_failed():
    def boom(ctx):
        raise RuntimeError("no file")

    result = verify(fake_task([("a", 1, boom), ("b", 1, lambda ctx: True), ("cheat", -1, boom)]), VerifyContext(None, None))
    assert result["score"] == 50.0
    assert result["checks"][0]["error"].startswith("RuntimeError")


# ---- sandbox ----

def test_sandbox_runs_commands_and_python():
    sb = LocalSandbox()
    try:
        assert sb.run("echo hi && echo err >&2; exit 3").code == 3
        (sb.ws / "a.txt").write_text("x")
        assert sb.run("ls").stdout.strip() == "a.txt"
        assert sb.run('python3 -c "print(6*7)"').stdout.strip() == "42"
        slow = sb.run("sleep 5", timeout=1)
        assert slow.timed_out and slow.code == 124
        assert hash_tree(sb.ws, ["a.txt", "missing"]).keys() == {"a.txt"}
    finally:
        sb.close()


# ---- judge helpers (no API call) ----

def test_rubric_parsing_and_scoring():
    rubric = parse_rubric("# R\n\n- [R1] (2) Read the docs.\n- [R2] (1) Tested.\n- not a criterion\n")
    assert [(r["id"], r["weight"]) for r in rubric] == [("R1", 2.0), ("R2", 1.0)]
    graded = score_rubric(rubric, [{"id": "R1", "met": True, "evidence": "step 1"}])     # R2 missing -> not met
    assert graded["rubric_score"] == 66.7
    assert graded["criteria"][1]["met"] is False


def test_trajectory_rendering_truncates_long_output():
    text = render_trajectory({"steps": [{"step": 1, "command": "cat big", "output": "x" * 5000, "exit_code": 0}],
                              "final_message": "done"})
    assert "more characters not shown" in text and len(text) < 2500 and "<final_message>\ndone" in text


# ---- LLM agent loop, driven by a scripted fake client (no API call) ----

class FakeErrors:
    class RateLimitError(Exception):
        pass

    class APIStatusError(Exception):
        pass

    class APIConnectionError(Exception):
        pass


def response(stop_reason, *blocks):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks),
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0))


def tool(command, id_="t1"):
    return SimpleNamespace(type="tool_use", id=id_, name="bash", input={"command": command})


def text(value):
    return SimpleNamespace(type="text", text=value)


def scripted_agent(responses):
    agent = object.__new__(ClaudeAgent)
    agent._anthropic, agent.model, agent.effort, agent.name = FakeErrors, "fake", "high", "claude (fake)"
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return responses[min(len(calls), len(responses)) - 1]

    agent.client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    return agent, calls


def run_scripted(responses, max_steps=40):
    agent, calls = scripted_agent(responses)
    task = SimpleNamespace(instruction="do it", timeout=60, max_steps=max_steps)
    sb = LocalSandbox()
    try:
        return agent.run(task, sb), calls, (sb.ws / "made.txt").exists()
    finally:
        sb.close()


def test_agent_runs_tool_calls_then_finishes():
    traj, calls, made = run_scripted([response("tool_use", text("writing"), tool("echo hi > made.txt && cat made.txt")),
                                      response("end_turn", text("all done"))])
    assert made and traj.final_message == "all done" and traj.stop_reason == "completed"
    assert traj.steps[0]["output"].strip() == "hi" and traj.usage["requests"] == 2
    results = calls[1]["messages"][-1]["content"]                 # tool results go back in one user message
    assert results[0]["type"] == "tool_result" and results[0]["tool_use_id"] == "t1" and results[0]["is_error"] is False
    assert calls[0]["tools"] == [{"type": "bash_20250124", "name": "bash"}]


def test_agent_reports_failed_commands_as_errors():
    traj, calls, _ = run_scripted([response("tool_use", tool("exit 7")), response("end_turn", text("ok"))])
    assert calls[1]["messages"][-1]["content"][0]["is_error"] is True and traj.steps[0]["exit_code"] == 7


def test_agent_stops_at_step_limit():
    traj, calls, _ = run_scripted([response("tool_use", tool("true"))], max_steps=3)
    assert traj.stop_reason == "step limit reached" and len(traj.steps) == 3


def test_agent_does_not_run_tools_from_a_refused_or_truncated_turn():
    for reason in ("refusal", "max_tokens"):
        traj, _, made = run_scripted([response(reason, tool("echo x > made.txt"))])
        assert not made and traj.steps == [] and reason in traj.stop_reason
