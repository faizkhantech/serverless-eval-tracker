import pytest

from eval_tracker.scoring import BadTrajectory, parse_lines, run_id_from_key, summarize

LINES = """{"task_id": "a", "passed": true, "reward": 1.0, "steps": 10}
{"task_id": "b", "passed": false, "reward": 0.5, "steps": 20}

{"task_id": "c", "passed": true}
"""


def test_summary():
    s = summarize("r1", parse_lines(LINES))
    assert (s.tasks, s.passed) == (3, 2)
    assert s.pass_rate == pytest.approx(2 / 3)
    assert s.mean_reward == pytest.approx((1.0 + 0.5 + 1.0) / 3)  # "c" has no reward: passed -> 1.0
    assert s.mean_steps == pytest.approx(10.0)


def test_item_numbers_are_strings_for_dynamodb():
    item = summarize("r1", parse_lines(LINES)).to_item()
    assert item["pass_rate"] == "0.6667" and item["tasks"] == 3


@pytest.mark.parametrize(
    "text, msg",
    [("not json", "line 1: not JSON"), ('{"task_id": "a"}', "needs at least"), ("\n\n", "no tasks")],
)
def test_bad_files_are_rejected(text, msg):
    with pytest.raises(BadTrajectory, match=msg):
        parse_lines(text)


def test_passed_must_be_true_not_just_truthy():
    s = summarize("r", parse_lines('{"task_id": "a", "passed": "false"}'))
    assert s.passed == 0


def test_run_id_from_key():
    assert run_id_from_key("runs/2026-12-17/swe-agent-v3.jsonl") == "2026-12-17/swe-agent-v3"
