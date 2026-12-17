# Checks the doors on the plan, without a cloud account: terraform test

mock_provider "google" {}
mock_provider "google-beta" {
  override_during = plan
  mock_resource "google_project_service_identity" {
    defaults = { member = "serviceAccount:iap" }
  }
}

variables {
  name              = "search"
  project           = "my-project"
  region            = "europe-west9"
  image             = "example.com/search:1"
  port              = 8080
  people            = ["ada@example.com", "bob@example.com"]
  password_variable = "SEARCH_PASSWORD"
  environment       = { DATABASE = "{database_user}@{database_name}" }
}

run "everybody_passes_through_the_proxy" {
  command = plan

  assert {
    condition     = google_cloud_run_v2_service.app.iap_enabled
    error_message = "Identity-Aware Proxy must protect the service."
  }
  assert {
    condition     = google_cloud_run_v2_service_iam_member.iap.member == "serviceAccount:iap"
    error_message = "Only the proxy can call the service."
  }
  assert {
    condition     = length(google_iap_web_cloud_run_service_iam_member.person) == 2
    error_message = "Each person needs access."
  }
}

run "the_database_is_private" {
  command = plan

  assert {
    condition     = !google_sql_database_instance.app.settings[0].ip_configuration[0].ipv4_enabled
    error_message = "The database must have no public address."
  }
}

run "the_environment_is_filled_in" {
  command = plan

  assert {
    condition     = local.app_environment["DATABASE"] == "app@app"
    error_message = "The words must be replaced."
  }
}
