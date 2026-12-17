# PostgreSQL. It has no password: the application signs in with its managed identity.

resource "random_string" "database" {
  length  = 6
  upper   = false
  special = false
}

resource "azurerm_postgresql_flexible_server" "app" {
  name                = "${var.name}-${random_string.database.result}" # unique in all of Azure
  resource_group_name = azurerm_resource_group.app.name
  location            = azurerm_resource_group.app.location
  version             = "17"
  sku_name            = "B_Standard_B1ms"
  storage_mb          = 32768

  public_network_access_enabled = false

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = data.azuread_client_config.current.tenant_id
  }

  lifecycle {
    ignore_changes = [zone] # Azure chooses it
  }
}

resource "azurerm_postgresql_flexible_server_database" "app" {
  name      = "app"
  server_id = azurerm_postgresql_flexible_server.app.id
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "app" {
  server_name         = azurerm_postgresql_flexible_server.app.name
  resource_group_name = azurerm_resource_group.app.name
  tenant_id           = data.azuread_client_config.current.tenant_id
  object_id           = azurerm_user_assigned_identity.app.principal_id
  principal_name      = azurerm_user_assigned_identity.app.name
  principal_type      = "ServicePrincipal"
}

# Azure only allows the extensions in this list. `vector` stores embeddings.
resource "azurerm_postgresql_flexible_server_configuration" "extensions" {
  name      = "azure.extensions"
  server_id = azurerm_postgresql_flexible_server.app.id
  value     = "VECTOR"
}
