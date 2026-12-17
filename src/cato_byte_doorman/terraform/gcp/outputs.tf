output "url" {
  description = "Address to open."
  value       = google_cloud_run_v2_service.app.uri
}

output "sign_in_host" {
  description = "Where people without a session must arrive."
  value       = "accounts.google.com"
}

output "private_addresses" {
  description = "Addresses that must not answer from the internet."
  value = {
    database = "${google_sql_database_instance.app.private_ip_address}:5432"
  }
}
