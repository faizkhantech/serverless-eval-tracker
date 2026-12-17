"""Lambda #2: behind API Gateway (HTTP API).

GET /runs            -> every run summary, best pass rate first
GET /runs/{run_id}   -> one run
"""

import json
import os
import urllib.parse

import boto3

table = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "eval-runs"))


def _response(status: int, body) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _clean(item: dict) -> dict:
    """Turn DynamoDB's Decimal/str numbers back into plain JSON numbers."""
    out = dict(item)
    for k in ("tasks", "passed"):
        out[k] = int(out[k])
    for k in ("pass_rate", "mean_reward", "mean_steps"):
        out[k] = float(out[k])
    return out


def handler(event, context):
    path_id = (event.get("pathParameters") or {}).get("run_id")
    if path_id:
        run_id = urllib.parse.unquote(path_id)
        item = table.get_item(Key={"run_id": run_id}).get("Item")
        return _response(200, _clean(item)) if item else _response(404, {"error": f"no run {run_id}"})

    items, kwargs = [], {}
    while True:  # a Scan returns at most 1 MB per call, so follow the pages
        page = table.scan(**kwargs)
        items += page.get("Items", [])
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    runs = sorted((_clean(i) for i in items), key=lambda r: -r["pass_rate"])
    return _response(200, {"runs": runs})
