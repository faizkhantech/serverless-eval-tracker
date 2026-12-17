"""Lambda #1: runs when a .jsonl file lands in the S3 bucket (an S3 event notification).

S3 event -> read the file -> score it -> save one row in DynamoDB.
"""

import os
import urllib.parse

import boto3

from eval_tracker.scoring import BadTrajectory, parse_lines, run_id_from_key, summarize

s3 = boto3.client("s3")
table = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "eval-runs"))


def handler(event, context):
    results = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])  # S3 URL-encodes keys in events
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
        run_id = run_id_from_key(key)
        try:
            summary = summarize(run_id, parse_lines(body))
        except BadTrajectory as e:
            print(f"skipped {key}: {e}")  # print() goes to CloudWatch Logs
            results.append({"key": key, "status": "rejected", "reason": str(e)})
            continue
        table.put_item(Item={**summary.to_item(), "source": f"s3://{bucket}/{key}"})
        print(f"scored {run_id}: {summary.passed}/{summary.tasks} passed")
        results.append({"key": key, "status": "scored", "run_id": run_id})
    return {"results": results}
