# PostgreSQL. Terraform creates its password and puts it directly in Secret Manager: "ephemeral" and
# "write-only" values are never saved in the state.

ephemeral "random_password" "database" {
  length  = 40
  special = false
}

resource "google_secret_manager_secret" "database" {
  secret_id  = "${var.name}-database"
  depends_on = [google_project_service.needed]
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "database" {
  secret                 = google_secret_manager_secret.database.id
  secret_data_wo         = ephemeral.random_password.database.result
  secret_data_wo_version = 1 # change both versions together to renew the password
}

resource "random_string" "database" {
  length  = 6
  upper   = false
  special = false
}

resource "google_sql_database_instance" "app" {
  name                = "${var.name}-${random_string.database.result}" # a deleted name stays taken
  region              = var.region
  database_version    = "POSTGRES_17"
  deletion_protection = false # `destroy` deletes the data: the tool warns about it
  depends_on          = [google_service_networking_connection.database]

  settings {
    edition = "ENTERPRISE"
    tier    = "db-f1-micro"
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.app.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }
    backup_configuration {
      enabled = true
    }
  }
}

resource "google_sql_database" "app" {
  name     = "app"
  instance = google_sql_database_instance.app.name
}

resource "google_sql_user" "app" {
  name                = "app"
  instance            = google_sql_database_instance.app.name
  password_wo         = ephemeral.random_password.database.result
  password_wo_version = 1
  deletion_policy     = "ABANDON" # it owns tables; it disappears with the instance
}
