# Entra ID: who can sign in, and with which role.

data "azuread_client_config" "current" {}

locals {
  issuer = "https://login.microsoftonline.com/${data.azuread_client_config.current.tenant_id}/v2.0"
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

resource "random_uuid" "role" {
  for_each = local.roles
}

resource "random_uuid" "scope" {}

resource "azuread_application" "app" {
  display_name = var.name
  owners       = [data.azuread_client_config.current.object_id]

  web {
    redirect_uris = ["${local.public_url}/_doorman/callback"]
  }

  api {
    requested_access_token_version = 2
    oauth2_permission_scope {
      id                         = random_uuid.scope.id
      value                      = "access"
      admin_consent_display_name = "Use ${var.name}"
      admin_consent_description  = "Use ${var.name} with your account."
    }
  }

  dynamic "app_role" {
    for_each = local.roles
    content {
      id                   = random_uuid.role[app_role.key].id
      value                = app_role.key
      display_name         = title(app_role.key)
      description          = "The role ${app_role.key} of ${var.name}."
      allowed_member_types = ["User"]
    }
  }

  lifecycle {
    ignore_changes = [identifier_uris] # set below
  }
}

resource "azuread_application_identifier_uri" "app" {
  application_id = azuread_application.app.id
  identifier_uri = "api://${azuread_application.app.client_id}"
}

# Without a role, Entra ID refuses the sign-in.
resource "azuread_service_principal" "app" {
  client_id                    = azuread_application.app.client_id
  app_role_assignment_required = true
  owners                       = [data.azuread_client_config.current.object_id]
}

# Nobody has to accept that the gateway uses the application for them.
resource "azuread_service_principal_delegated_permission_grant" "app" {
  service_principal_object_id          = azuread_service_principal.app.object_id
  resource_service_principal_object_id = azuread_service_principal.app.object_id
  claim_values                         = ["access"]
}

data "azuread_user" "person" {
  for_each            = local.people
  user_principal_name = each.value.account
}

resource "azuread_app_role_assignment" "person" {
  for_each            = local.people
  app_role_id         = random_uuid.role[each.value.role].id
  principal_object_id = data.azuread_user.person[each.key].object_id
  resource_object_id  = azuread_service_principal.app.object_id
}

# Entra ID trusts the managed identity of the gateway, so the gateway needs no secret.
resource "azuread_application_federated_identity_credential" "gateway" {
  application_id = azuread_application.app.id
  display_name   = "gateway"
  description    = "Managed identity of the sign-in gateway"
  issuer         = local.issuer
  subject        = azurerm_user_assigned_identity.gateway.principal_id
  audiences      = ["api://AzureADTokenExchange"]
}
