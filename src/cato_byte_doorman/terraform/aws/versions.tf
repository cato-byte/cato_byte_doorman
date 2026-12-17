terraform {
  required_version = ">= 1.11"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }
}

# Uses your AWS sign-in: `aws sso login`, or the profile in AWS_PROFILE.
provider "aws" {
  region = var.region
  default_tags {
    tags = { Application = var.name, ManagedBy = "cato_byte_doorman" }
  }
}
