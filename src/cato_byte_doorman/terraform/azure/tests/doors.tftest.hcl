# Checks the doors on the plan, without a cloud account: terraform test

mock_provider "azurerm" {}
mock_provider "random" {}
mock_provider "azuread" {
  mock_data "azuread_client_config" {
    defaults = {
      tenant_id = "11111111-1111-1111-1111-111111111111"
      object_id = "22222222-2222-2222-2222-222222222222"
    }
  }
  mock_data "azuread_user" {
    defaults = { object_id = "33333333-3333-3333-3333-333333333333" }
  }
}

variables {
  name            = "search"
  region          = "westeurope"
  subscription_id = "00000000-0000-0000-0000-000000000000"
  image           = "example.com/search:1"
  gateway_image   = "example.com/gateway:1"
  port            = 8080
  administrators  = ["ada@example.com"]
  readers         = ["ada@example.com", "bob@example.com"]
  environment     = { DATABASE = "{database_name}", PATTERN = "{other} text {" }
}

run "only_the_gateway_is_open" {
  command = plan

  assert {
    condition     = azurerm_container_app.gateway.ingress[0].external_enabled
    error_message = "People must reach the gateway."
  }
  assert {
    condition     = !azurerm_container_app.app.ingress[0].external_enabled
    error_message = "The application must be private."
  }
  assert {
    condition     = !azurerm_postgresql_flexible_server.app.public_network_access_enabled
    error_message = "The database must be private."
  }
}

run "there_is_no_password" {
  command = plan

  assert {
    condition     = !azurerm_postgresql_flexible_server.app.authentication[0].password_auth_enabled
    error_message = "The database must refuse passwords."
  }
  assert {
    condition     = !contains(keys(local.gateway_environment), "GATEWAY_CLIENT_SECRET")
    error_message = "The gateway must use its managed identity."
  }
}

run "only_chosen_people_sign_in" {
  command = plan

  assert {
    condition     = azuread_service_principal.app.app_role_assignment_required
    error_message = "Entra ID must refuse people without a role."
  }
  assert {
    condition     = length(azuread_app_role_assignment.person) == 3
    error_message = "Each person needs each of their roles."
  }
}

run "the_environment_is_filled_in" {
  command = plan

  assert {
    condition     = local.app_environment["DATABASE"] == "app"
    error_message = "{database_name} must be replaced."
  }
  assert {
    condition     = local.app_environment["PATTERN"] == "{other} text {"
    error_message = "Other text must not change."
  }
}

run "refuses_a_bad_name" {
  command = plan
  variables { name = "Bad Name" }
  expect_failures = [var.name]
}
