# Google Cloud has its own doorman, Identity-Aware Proxy (IAP), so this module needs no gateway. IAP
# signs people in, then sends their identity to the application in the header
# X-Goog-IAP-JWT-Assertion. The application must check its signature.

data "google_project" "current" {}

locals {
  # This is the audience that IAP writes in its tokens.
  audience = "/projects/${data.google_project.current.number}/locations/${var.region}/services/${var.name}"

  words = {
    "{database_host}" = google_sql_database_instance.app.private_ip_address
    "{database_name}" = google_sql_database.app.name
    "{database_user}" = google_sql_user.app.name
    "{issuer}"        = "https://cloud.google.com/iap"
    "{audience}"      = local.audience
  }
  app_environment = {
    for name, value in var.environment : name => join("", [
      # Cut the value into words and text, then replace the words.
      for part in regexall("\\{[a-z_]+\\}|[^{]+|\\{", value) : lookup(local.words, part, part)
    ])
  }
}

# The identity of the application. It can read one secret, and nothing else.
resource "google_service_account" "app" {
  account_id   = "${var.name}-app" # at least 6 characters
  display_name = "Application ${var.name}"
}

resource "google_secret_manager_secret_iam_member" "app" {
  secret_id = google_secret_manager_secret.database.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.app.member
}

resource "google_cloud_run_v2_service" "app" {
  name                = var.name
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL" # through IAP only
  iap_enabled         = true
  deletion_protection = false
  depends_on = [
    google_secret_manager_secret_iam_member.app,
    google_secret_manager_secret_version.database,
  ]

  template {
    service_account = google_service_account.app.email

    scaling {
      min_instance_count = 1
      max_instance_count = 1
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = google_compute_network.app.id
        subnetwork = google_compute_subnetwork.app.id
      }
    }

    containers {
      image = var.image
      ports {
        container_port = var.port
      }
      resources {
        limits            = { cpu = "1", memory = "${var.memory}Gi" }
        cpu_idle          = false # background work continues between two requests
        startup_cpu_boost = true
      }

      dynamic "env" {
        for_each = local.app_environment
        content {
          name  = env.key
          value = env.value
        }
      }

      env {
        name = var.password_variable
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.database.secret_id
            version = "latest"
          }
        }
      }
    }
  }
}

# Only IAP can call the service...
resource "google_project_service_identity" "iap" {
  provider = google-beta
  service  = "iap.googleapis.com"
}

resource "google_cloud_run_v2_service_iam_member" "iap" {
  name     = google_cloud_run_v2_service.app.name
  location = var.region
  role     = "roles/run.invoker"
  member   = google_project_service_identity.iap.member
}

# ...and IAP only lets these people in.
resource "google_iap_web_cloud_run_service_iam_member" "person" {
  for_each               = var.people
  cloud_run_service_name = google_cloud_run_v2_service.app.name
  location               = var.region
  role                   = "roles/iap.httpsResourceAccessor"
  member                 = "user:${each.key}"
}
