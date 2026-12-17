# Checks the doors on the plan, without a cloud account: terraform test

mock_provider "random" {}
mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["eu-west-3a", "eu-west-3b", "eu-west-3c"] }
  }
}

variables {
  name              = "search"
  region            = "eu-west-3"
  image             = "example.com/search:1"
  gateway_image     = "example.com/gateway:1"
  port              = 8080
  administrators    = ["ada@example.com"]
  readers           = ["ada@example.com", "bob@example.com"]
  password_variable = "SEARCH_PASSWORD"
  environment       = { DATABASE = "{database_user}@{database_name}" }
}

run "only_cloudfront_is_open" {
  command = plan

  assert {
    condition     = aws_lb.app.internal
    error_message = "The load balancer must be private."
  }
  assert {
    condition     = !aws_db_instance.app.publicly_accessible
    error_message = "The database must be private."
  }
  assert {
    condition = alltrue([
      for service in aws_ecs_service.container : !service.network_configuration[0].assign_public_ip
    ])
    error_message = "The containers must have no public address."
  }
  assert {
    condition = alltrue([
      for rule in [
        aws_vpc_security_group_ingress_rule.load_balancer,
        aws_vpc_security_group_ingress_rule.gateway,
        aws_vpc_security_group_ingress_rule.application,
        aws_vpc_security_group_ingress_rule.database,
      ] : rule.cidr_ipv4 == null && rule.cidr_ipv6 == null
    ])
    error_message = "No door can accept a range of addresses."
  }
}

run "only_chosen_people_sign_in" {
  command = plan

  assert {
    condition     = aws_cognito_user_pool.app.admin_create_user_config[0].allow_admin_create_user_only
    error_message = "Nobody can register alone."
  }
  assert {
    condition     = aws_cognito_user_pool.app.mfa_configuration == "ON"
    error_message = "Everybody needs a second factor."
  }
  assert {
    condition     = length(aws_cognito_user.person) == 2 && length(aws_cognito_user_in_group.person) == 3
    error_message = "One account for each person, and all their roles."
  }
}

run "the_environment_is_filled_in" {
  command = plan

  assert {
    condition     = local.app_environment["DATABASE"] == "app@app"
    error_message = "The words must be replaced."
  }
  assert {
    condition     = contains(keys(local.containers.application.secrets), "SEARCH_PASSWORD")
    error_message = "The application must receive the password in its variable."
  }
}
