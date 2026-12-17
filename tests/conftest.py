"""Tests run against moto, an in-memory fake of AWS. No AWS account, no cost, nothing leaves the laptop."""

import importlib
import os

import boto3
import pytest
from moto import mock_aws

os.environ.update(
    AWS_DEFAULT_REGION="ap-south-1",
    AWS_ACCESS_KEY_ID="testing",  # fake keys, so a real account can never be hit by accident
    AWS_SECRET_ACCESS_KEY="testing",
    TABLE_NAME="eval-runs",
)
BUCKET = "eval-tracker-runs-test"


@pytest.fixture()
def aws():
    with mock_aws():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        boto3.client("dynamodb").create_table(
            TableName="eval-runs",
            KeySchema=[{"AttributeName": "run_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "run_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        # The Lambda modules create their AWS clients at import time (as real Lambdas do, to reuse them
        # across calls), so import them again inside the fake AWS.
        import eval_tracker.api
        import eval_tracker.ingest

        yield {
            "s3": s3,
            "ingest": importlib.reload(eval_tracker.ingest),
            "api": importlib.reload(eval_tracker.api),
        }


def s3_event(key: str) -> dict:
    """The shape of the event S3 sends to Lambda when a file is uploaded."""
    return {"Records": [{"s3": {"bucket": {"name": BUCKET}, "object": {"key": key}}}]}
