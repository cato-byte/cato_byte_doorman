output "url" {
  description = "Address to open."
  value       = local.public_url
}

output "sign_in_host" {
  description = "Where people without a session must arrive."
  value       = "login.microsoftonline.com"
}

output "private_addresses" {
  description = "Addresses that must not answer from the internet."
  value = {
    application = "${var.name}-app.internal.${azurerm_container_app_environment.app.default_domain}:443"
    database    = "${azurerm_postgresql_flexible_server.app.fqdn}:5432"
  }
}
