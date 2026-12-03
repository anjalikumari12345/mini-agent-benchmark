"""Workspaces where an agent's shell commands run.

LocalSandbox  - a temporary directory on this machine. Fast, but NOT isolated:
                use it only for trusted agents (oracle, noop, shortcut) and tests.
DockerSandbox - a container with no network. Use this for LLM agents, whose
                commands are untrusted model output.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

OUTPUT_LIMIT = 20_000      # characters of command output kept


@dataclass
class Result:
    stdout: str
    stderr: str
    code: int
    seconds: float
    timed_out: bool = False

    @property
    def output(self) -> str:
        """Combined output as an agent sees it."""
        text = self.stdout + (("\n" if self.stdout and self.stderr else "") + self.stderr)
        if self.timed_out:
            text += "\n[command timed out]"
        if len(text) > OUTPUT_LIMIT:
            text = text[:OUTPUT_LIMIT] + f"\n[output truncated, {len(text) - OUTPUT_LIMIT} more characters]"
        return text


def _find_bash() -> str:
    """Locate bash. On Windows prefer Git Bash: `bash.exe` on PATH may be the WSL launcher."""
    if os.name == "nt":
        for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            for sub in (r"Git\bin\bash.exe", r"Git\usr\bin\bash.exe"):
                candidate = Path(root) / sub if root else None
                if candidate and candidate.exists():
                    return str(candidate)
    found = shutil.which("bash")
    if not found:
        raise RuntimeError("bash was not found. Install Git Bash (Windows) or use --sandbox docker.")
    return found


class LocalSandbox:
    def __init__(self):
        self._root = Path(tempfile.mkdtemp(prefix="minibench-"))
        self.ws = self._root / "work"
        self.ws.mkdir()
        # make `python` and `python3` resolve to the interpreter running the harness
        bin_dir = self._root / "bin"
        bin_dir.mkdir()
        exe = Path(sys.executable).as_posix()
        for name in ("python", "python3"):
            shim = bin_dir / name
            shim.write_text(f'#!/bin/sh\nexec "{exe}" "$@"\n', newline="\n")
            shim.chmod(0o755)
        self._bash = _find_bash()
        self._env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
                         PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

    def run(self, command: str, timeout: float = 60, env: dict | None = None) -> Result:
        start = time.monotonic()
        try:
            p = subprocess.run([self._bash, "-c", command], cwd=self.ws, env={**self._env, **(env or {})},
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            return Result(p.stdout, p.stderr, p.returncode, time.monotonic() - start)
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return Result(out, "", 124, time.monotonic() - start, timed_out=True)

    def close(self) -> None:
        shutil.rmtree(self._root, ignore_errors=True)


class DockerSandbox:
    """One container per task, no network, workspace mounted at /work."""

    def __init__(self, image: str = "python:3.12-slim"):
        self._root = Path(tempfile.mkdtemp(prefix="minibench-"))
        self.ws = self._root / "work"
        self.ws.mkdir()
        started = subprocess.run(
            ["docker", "run", "-d", "--rm", "--network", "none", "--memory", "1g", "--cpus", "1",
             "-v", f"{self.ws}:/work", "-w", "/work", image, "sleep", "infinity"],
            capture_output=True, text=True)
        if started.returncode != 0:
            shutil.rmtree(self._root, ignore_errors=True)
            raise RuntimeError("could not start the Docker sandbox: " + started.stderr.strip())
        self._id = started.stdout.strip()

    def run(self, command: str, timeout: float = 60, env: dict | None = None) -> Result:
        flags = [x for k, v in (env or {}).items() for x in ("-e", f"{k}={v}")]
        start = time.monotonic()
        try:
            p = subprocess.run(["docker", "exec", *flags, self._id, "bash", "-c", command],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            return Result(p.stdout, p.stderr, p.returncode, time.monotonic() - start)
        except subprocess.TimeoutExpired:
            return Result("", "", 124, time.monotonic() - start, timed_out=True)

    def close(self) -> None:
        subprocess.run(["docker", "kill", self._id], capture_output=True)
        shutil.rmtree(self._root, ignore_errors=True)


def make_sandbox(kind: str):
    if kind == "local":
        return LocalSandbox()
    if kind == "docker":
        return DockerSandbox()
    raise ValueError(f"unknown sandbox {kind!r}")
