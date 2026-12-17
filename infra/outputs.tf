output "bucket" {
  description = "Upload run files here, under runs/"
  value       = aws_s3_bucket.runs.bucket
}

output "api_url" {
  description = "Base URL of the API: GET {api_url}/runs"
  value       = aws_apigatewayv2_api.http.api_endpoint
}

output "table" {
  value = aws_dynamodb_table.runs.name
}

output "dlq_url" {
  description = "Events the ingest Lambda failed on after retries"
  value       = aws_sqs_queue.ingest_dlq.url
}
