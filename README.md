# Serverless Eval Tracker (AWS)

Score AI-agent evaluation runs on AWS without running a single server.

Upload a run (a JSONL file with one line per task the agent attempted) to S3. A Lambda function scores it
(pass rate, mean reward, mean steps) and stores the summary in DynamoDB. A small REST API on API Gateway
serves the results. All infrastructure is defined in Terraform.

```
 runs/<id>.jsonl                         ┌───────────────┐
 ───────────────► S3 bucket ──event────► │ Lambda ingest │──► DynamoDB  ◄──┐
                  (private, encrypted)   └──────┬────────┘   (runs table)  │
                                                │ fails after 2 retries     │
                                                ▼                           │
                                         SQS dead-letter queue              │
                                                                            │
 GET /runs, GET /runs/{id} ──► API Gateway (HTTP API) ──► Lambda api ───────┘
```

| Piece | AWS service | Why |
|---|---|---|
| Storage for uploaded runs | S3 (public access blocked, SSE-S3 encryption) | Cheap, durable, emits an event on every upload |
| Scoring | Lambda (Python 3.13) | Runs only when a file arrives; no server to manage |
| Results | DynamoDB, on-demand billing | Key-value lookups by `run_id`, pay per request |
| API | API Gateway HTTP API + Lambda | Simple, cheap REST endpoints with throttling |
| Failures | Lambda async retries + SQS dead-letter queue | A failed event is kept 14 days, never silently lost |
| Logs | CloudWatch Logs (14-day retention) | `print()` in a Lambda lands here |
| Permissions | One IAM role per Lambda, least privilege | `ingest` can only read `runs/*` and write the table; `api` can only read the table |
| Infrastructure | Terraform (AWS provider 6.x) | The whole stack is created and destroyed with one command |
| CI / deploy | GitHub Actions; deploy via OIDC | Tests and `terraform validate` on every push; deploys without stored AWS keys |

## Run file format

```json
{"task_id": "fix-null-check", "passed": true, "reward": 1.0, "steps": 12}
{"task_id": "upgrade-dependency", "passed": false, "reward": 0.25, "steps": 30}
```

`task_id` and `passed` are required. `reward` defaults to 1.0 when passed and 0.0 otherwise; `steps` defaults to 0.
A file that isn't valid is logged and skipped. See [sample/](sample/).

## Run the tests (no AWS account needed)

```bash
uv sync
uv run pytest -q
```

The tests use [moto](https://github.com/getmoto/moto), an in-memory fake of AWS, and go through the whole path:
upload to S3, the ingest Lambda, DynamoDB, and the API Lambda.

## Deploy to your own AWS account

Needs Terraform 1.6+, the AWS CLI, and credentials (`aws configure` or `aws sso login`). Everything used fits the
AWS Free Tier for light use; run `terraform destroy` when you're done.

```bash
cd infra
terraform init
terraform apply                       # creates the stack in ap-south-1 (change with -var region=...)

BUCKET=$(terraform output -raw bucket)
API=$(terraform output -raw api_url)

aws s3 cp ../sample/swe-agent-v3.jsonl "s3://$BUCKET/runs/2026-12-17/swe-agent-v3.jsonl"
sleep 5
curl "$API/runs"
curl "$API/runs/2026-12-17/swe-agent-v3"

terraform destroy                     # removes everything, including uploaded files
```

### Deploy code from GitHub Actions without AWS keys (optional)

```bash
terraform apply -var 'github_repo=<owner>/serverless-eval-tracker'
terraform output github_deploy_role_arn   # save as the repository secret AWS_DEPLOY_ROLE_ARN
```

Then run **Actions → Deploy**. GitHub issues a short-lived OIDC token, AWS exchanges it for temporary credentials
of a role that only workflows on this repository's `main` branch can assume, and that role can only update the two
Lambdas' code.

## Design notes

- **No loops.** Results go to DynamoDB, never back into the bucket, so the ingest function can't trigger itself.
- **Safe to re-run.** Re-uploading the same file overwrites the same `run_id`, so duplicate S3 events are harmless.
- **Numbers in DynamoDB** are stored as strings rounded to 4 places (DynamoDB doesn't accept Python floats) and
  turned back into numbers by the API.
- **Scans** in `GET /runs` follow `LastEvaluatedKey`, so the list stays complete past DynamoDB's 1 MB page size.
