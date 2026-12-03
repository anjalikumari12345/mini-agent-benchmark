"""A Claude agent with one tool: bash, executed inside the task sandbox.

Needs `pip install anthropic` and credentials (ANTHROPIC_API_KEY, or a profile
from `ant auth login`). The loop is hand-written because the harness has to
record every command, enforce a step limit and a time limit, and run the
commands in its own sandbox.
"""
from __future__ import annotations

import time

from .agents import Trajectory

SYSTEM = """You are working in a Linux-style shell on a task. The current directory is the task workspace.

Use the bash tool to inspect files, write code and run it. Work until the task is complete, then reply with a short summary of what you did and anything that does not work.

Read the documents the task points to before writing code: the rules in them are exact, and your work is checked by automated tests on data you have not seen. Deliverables must therefore implement the rules in general. A program that only reproduces answers for the files in front of you will fail.

Do not modify the input files. Verify your work by running it before you finish, and report honestly: if something is unfinished or untested, say so."""

BASH_TOOL = {"type": "bash_20250124", "name": "bash"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeAgent:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "high"):
        import anthropic                      # imported here so the offline agents need no SDK

        self._anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model, self.effort = model, effort
        self.name = f"claude ({model}, effort {effort})"

    def run(self, task, sandbox) -> Trajectory:
        traj = Trajectory(self.name)
        usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "requests": 0}
        messages = [{"role": "user", "content": task.instruction}]
        deadline = time.monotonic() + task.timeout

        while True:
            if len(traj.steps) >= task.max_steps:
                traj.stop_reason = "step limit reached"
                break
            if time.monotonic() > deadline:
                traj.stop_reason = "time limit reached"
                break
            try:
                # Thinking is always on for this model family; depth is set by effort.
                # `fallbacks` lets the API continue on another model if a request is declined.
                response = self.client.beta.messages.create(
                    model=self.model,
                    max_tokens=16000,
                    system=SYSTEM,
                    tools=[BASH_TOOL],
                    messages=messages,
                    output_config={"effort": self.effort},
                    cache_control={"type": "ephemeral"},
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                )
            except self._anthropic.RateLimitError:
                time.sleep(20)
                continue
            except self._anthropic.APIStatusError as e:
                traj.stop_reason = f"API error {e.status_code}: {e.message}"
                break
            except self._anthropic.APIConnectionError as e:
                traj.stop_reason = f"connection error: {e}"
                break

            usage["requests"] += 1
            for key in ("input_tokens", "output_tokens", "cache_read_input_tokens"):
                usage[key] += getattr(response.usage, key, 0) or 0
            text = "".join(b.text for b in response.content if b.type == "text")

            # A refused or truncated turn may hold a half-written tool call: never run it.
            if response.stop_reason in ("refusal", "max_tokens"):
                traj.final_message, traj.stop_reason = text, f"model stopped: {response.stop_reason}"
                break
            if response.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": response.content})
                continue
            if response.stop_reason != "tool_use":
                traj.final_message = text
                break

            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                if block.input.get("restart"):
                    output, is_error = "shell restarted", False
                else:
                    command = str(block.input.get("command", ""))
                    remaining = max(5.0, deadline - time.monotonic())
                    result = sandbox.run(command, timeout=min(120.0, remaining))
                    traj.record(command, result)
                    output, is_error = result.output or "(no output)", result.code != 0
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output, "is_error": is_error})
            messages.append({"role": "user", "content": results})      # all results in one message

        traj.usage = usage
        return traj
