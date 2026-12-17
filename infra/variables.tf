variable "region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "ap-south-1" # Mumbai
}

variable "project" {
  description = "Prefix for every resource name"
  type        = string
  default     = "eval-tracker"
}
