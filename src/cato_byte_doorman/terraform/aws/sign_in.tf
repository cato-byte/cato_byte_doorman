# Cognito: who can sign in, and with which role. Each person receives an invitation by e-mail.

locals {
  issuer = "https://${aws_cognito_user_pool.app.endpoint}"
  roles = {
    administrator = var.administrators
    reader        = var.readers
  }
  # One entry for each person and role: "reader ada@example.com"
  people = merge([
    for role, accounts in local.roles : {
      for account in accounts : "${role} ${account}" => { role = role, account = account }
    }
  ]...)
}

resource "random_string" "domain" {
  length  = 8
  upper   = false
  special = false
}

resource "aws_cognito_user_pool" "app" {
  name                     = var.name
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  mfa_configuration        = "ON"

  software_token_mfa_configuration {
    enabled = true
  }

  admin_create_user_config {
    allow_admin_create_user_only = true # nobody can register alone
  }

  password_policy {
    minimum_length                   = 14
    require_lowercase                = false
    require_numbers                  = false
    require_symbols                  = false
    require_uppercase                = false
    temporary_password_validity_days = 7
  }
}

resource "aws_cognito_user_pool_domain" "app" {
  domain       = "${var.name}-${random_string.domain.result}" # unique in the region
  user_pool_id = aws_cognito_user_pool.app.id
}

resource "aws_cognito_user_pool_client" "gateway" {
  name                                 = "gateway"
  user_pool_id                         = aws_cognito_user_pool.app.id
  generate_secret                      = true
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = ["${local.public_url}/_doorman/callback"]
  logout_urls                          = ["${local.public_url}/"]
  prevent_user_existence_errors        = "ENABLED"
  enable_token_revocation              = true
  refresh_token_validity               = 1 # day
}

resource "aws_cognito_user_group" "role" {
  for_each     = local.roles
  name         = each.key
  user_pool_id = aws_cognito_user_pool.app.id
}

resource "aws_cognito_user" "person" {
  for_each     = setunion(var.administrators, var.readers)
  user_pool_id = aws_cognito_user_pool.app.id
  username     = each.key
  attributes   = { email = each.key, email_verified = true }
}

resource "aws_cognito_user_in_group" "person" {
  for_each     = local.people
  user_pool_id = aws_cognito_user_pool.app.id
  group_name   = aws_cognito_user_group.role[each.value.role].name
  username     = aws_cognito_user.person[each.value.account].username
}

# Cognito has no managed identity, so the gateway needs a secret. Only its own role can read it.
resource "aws_secretsmanager_secret" "gateway" {
  name_prefix             = "${var.name}-gateway-"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "gateway" {
  secret_id     = aws_secretsmanager_secret.gateway.id
  secret_string = aws_cognito_user_pool_client.gateway.client_secret
}
