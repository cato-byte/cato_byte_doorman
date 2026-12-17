# Two containers: the gateway, open to the internet, and the application, which only the gateway can
# reach. Each one has its own identity, and so its own rights.

locals {
  public_url = "https://${var.name}-gateway.${azurerm_container_app_environment.app.default_domain}"
  app_url    = "https://${var.name}-app.internal.${azurerm_container_app_environment.app.default_domain}"

  words = {
    "{database_host}" = azurerm_postgresql_flexible_server.app.fqdn
    "{database_name}" = azurerm_postgresql_flexible_server_database.app.name
    "{database_user}" = azurerm_user_assigned_identity.app.name
    "{issuer}"        = local.issuer
    "{audience}"      = azuread_application.app.client_id
  }
  app_environment = merge(
    {
      for name, value in var.environment : name => join("", [
        # Cut the value into words and text, then replace the words.
        for part in regexall("\\{[a-z_]+\\}|[^{]+|\\{", value) : lookup(local.words, part, part)
      ])
    },
    { AZURE_CLIENT_ID = azurerm_user_assigned_identity.app.client_id }
  )
  gateway_environment = {
    AZURE_CLIENT_ID         = azurerm_user_assigned_identity.gateway.client_id
    GATEWAY_PUBLIC_URL      = local.public_url
    GATEWAY_APP_URL         = local.app_url
    GATEWAY_ISSUER          = local.issuer
    GATEWAY_CLIENT_ID       = azuread_application.app.client_id
    GATEWAY_CLIENT_IDENTITY = "azure"
    GATEWAY_SCOPES          = "openid profile offline_access api://${azuread_application.app.client_id}/access"
  }
}

resource "azurerm_user_assigned_identity" "app" {
  name                = "${var.name}-app"
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
}

resource "azurerm_user_assigned_identity" "gateway" {
  name                = "${var.name}-gateway"
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
}

resource "azurerm_log_analytics_workspace" "app" {
  name                = var.name
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
  retention_in_days   = 30
}

resource "azurerm_container_app_environment" "app" {
  name                       = var.name
  resource_group_name        = azurerm_resource_group.app.name
  location                   = azurerm_resource_group.app.location
  infrastructure_subnet_id   = azurerm_subnet.containers.id
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.app.id

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }

  lifecycle {
    ignore_changes = [infrastructure_resource_group_name] # Azure chooses it
  }
}

resource "azurerm_container_app" "app" {
  name                         = "${var.name}-app"
  resource_group_name          = azurerm_resource_group.app.name
  container_app_environment_id = azurerm_container_app_environment.app.id
  workload_profile_name        = "Consumption"
  revision_mode                = "Single" # the old version serves until the new one is healthy

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  ingress {
    external_enabled = false
    target_port      = var.port
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 1
    max_replicas = 1
    container {
      name   = "app"
      image  = var.image
      cpu    = var.memory / 2
      memory = "${var.memory}Gi"

      dynamic "env" {
        for_each = local.app_environment
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }

  depends_on = [ # the application connects when it starts
    azurerm_private_endpoint.database,
    azurerm_private_dns_zone_virtual_network_link.database,
    azurerm_postgresql_flexible_server_active_directory_administrator.app,
    azurerm_postgresql_flexible_server_configuration.extensions,
  ]
}

resource "azurerm_container_app" "gateway" {
  name                         = "${var.name}-gateway"
  resource_group_name          = azurerm_resource_group.app.name
  container_app_environment_id = azurerm_container_app_environment.app.id
  workload_profile_name        = "Consumption"
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.gateway.id]
  }

  ingress {
    external_enabled = true # the only door
    target_port      = 8000
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 1
    max_replicas = 1 # it keeps the sessions in memory
    container {
      name   = "gateway"
      image  = var.gateway_image
      cpu    = 0.25
      memory = "0.5Gi"

      dynamic "env" {
        for_each = local.gateway_environment
        content {
          name  = env.key
          value = env.value
        }
      }

      liveness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/_doorman/health"
      }
    }
  }
}
