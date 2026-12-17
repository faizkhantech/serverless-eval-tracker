"""Pure scoring logic. No AWS here, so it is easy to read and test.

A run is a JSONL file: one line per task the agent attempted, for example
    {"task_id": "fix-bug-12", "passed": true, "reward": 1.0, "steps": 14}
"""

import json
from dataclasses import asdict, dataclass


class BadTrajectory(ValueError):
    """A line in the uploaded file is not valid."""


@dataclass
class RunSummary:
    run_id: str
    tasks: int
    passed: int
    pass_rate: float  # passed / tasks, 0..1
    mean_reward: float
    mean_steps: float

    def to_item(self) -> dict:
        """DynamoDB doesn't accept Python floats, so numbers are stored as strings rounded to 4 places."""
        item = asdict(self)
        for k in ("pass_rate", "mean_reward", "mean_steps"):
            item[k] = f"{item[k]:.4f}"
        return item


def parse_lines(text: str) -> list[dict]:
    rows = []
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise BadTrajectory(f"line {n}: not JSON ({e.msg})") from None
        if not isinstance(row, dict) or "task_id" not in row or "passed" not in row:
            raise BadTrajectory(f"line {n}: needs at least task_id and passed")
        rows.append(row)
    if not rows:
        raise BadTrajectory("file has no tasks")
    return rows


def summarize(run_id: str, rows: list[dict]) -> RunSummary:
    tasks = len(rows)
    passed = sum(1 for r in rows if r["passed"] is True)
    # A task without an explicit reward gets 1.0 if it passed, else 0.0.
    rewards = [float(r.get("reward", 1.0 if r["passed"] is True else 0.0)) for r in rows]
    steps = [int(r.get("steps", 0)) for r in rows]
    return RunSummary(
        run_id=run_id,
        tasks=tasks,
        passed=passed,
        pass_rate=passed / tasks,
        mean_reward=sum(rewards) / tasks,
        mean_steps=sum(steps) / tasks,
    )


def run_id_from_key(key: str) -> str:
    """runs/2026-12-17/swe-agent-v3.jsonl -> 2026-12-17/swe-agent-v3"""
    key = key.removeprefix("runs/")
    return key.rsplit(".", 1)[0] if key.endswith(".jsonl") else key
