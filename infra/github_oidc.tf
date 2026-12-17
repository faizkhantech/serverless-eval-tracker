# Optional: lets the GitHub Actions "Deploy" workflow deploy without storing any AWS keys in GitHub.
# GitHub gives the workflow a short-lived OIDC token; AWS trades it for temporary credentials of this role,
# and only for workflows on this repository's main branch.
# Turn on with: terraform apply -var 'github_repo=faizkhantech/serverless-eval-tracker'

variable "github_repo" {
  description = "owner/name of the GitHub repository allowed to deploy (empty = don't create the deploy role)"
  type        = string
  default     = ""
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.github_repo == "" ? 0 : 1
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "github_assume" {
  count = var.github_repo == "" ? 0 : 1
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github[0].arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals" # exact match: only the main branch of this one repository
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repo}:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "github_deploy" {
  count              = var.github_repo == "" ? 0 : 1
  name               = "${var.project}-github-deploy"
  assume_role_policy = data.aws_iam_policy_document.github_assume[0].json
}

# Deploying only updates the Lambda code; creating or deleting infrastructure stays a manual `terraform apply`.
resource "aws_iam_role_policy" "github_deploy" {
  count = var.github_repo == "" ? 0 : 1
  role  = aws_iam_role.github_deploy[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:UpdateFunctionCode", "lambda:GetFunction"]
      Resource = [aws_lambda_function.ingest.arn, aws_lambda_function.api.arn]
    }]
  })
}

output "github_deploy_role_arn" {
  description = "Put this in the repository secret AWS_DEPLOY_ROLE_ARN"
  value       = var.github_repo == "" ? null : aws_iam_role.github_deploy[0].arn
}
