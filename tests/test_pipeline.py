"""End to end on fake AWS: upload to S3 -> ingest Lambda -> DynamoDB -> API Lambda."""

import json
from pathlib import Path

from conftest import BUCKET, s3_event

SAMPLE = (Path(__file__).parent.parent / "sample" / "swe-agent-v3.jsonl").read_text()


def upload(aws, key, body):
    aws["s3"].put_object(Bucket=BUCKET, Key=key, Body=body.encode())
    return aws["ingest"].handler(s3_event(key), None)


def get(aws, run_id=None):
    event = {"pathParameters": {"run_id": run_id}} if run_id else {}
    r = aws["api"].handler(event, None)
    return r["statusCode"], json.loads(r["body"])


def test_upload_is_scored_and_served(aws):
    out = upload(aws, "runs/2026-12-17/swe-agent-v3.jsonl", SAMPLE)
    assert out["results"][0]["status"] == "scored"
    status, run = get(aws, "2026-12-17/swe-agent-v3")
    assert status == 200
    assert run["tasks"] == 4 and run["passed"] == 3 and run["pass_rate"] == 0.75
    assert run["source"] == f"s3://{BUCKET}/runs/2026-12-17/swe-agent-v3.jsonl"


def test_list_is_sorted_by_pass_rate(aws):
    upload(aws, "runs/weak.jsonl", '{"task_id": "a", "passed": false}\n{"task_id": "b", "passed": true}')
    upload(aws, "runs/strong.jsonl", SAMPLE)
    status, body = get(aws)
    assert status == 200 and [r["run_id"] for r in body["runs"]] == ["strong", "weak"]


def test_bad_file_is_skipped_not_crashed(aws):
    out = upload(aws, "runs/broken.jsonl", "this is not json")
    assert out["results"][0]["status"] == "rejected"
    assert get(aws, "broken")[0] == 404


def test_url_encoded_keys_from_s3_events(aws):
    aws["s3"].put_object(Bucket=BUCKET, Key="runs/my run.jsonl", Body=SAMPLE.encode())
    aws["ingest"].handler(s3_event("runs/my+run.jsonl"), None)  # S3 sends spaces as '+'
    assert get(aws, "my run")[0] == 200
