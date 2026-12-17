terraform {
  required_version = ">= 1.11"
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.0" }
    azuread = { source = "hashicorp/azuread", version = "~> 3.0" }
    random  = { source = "hashicorp/random", version = "~> 3.7" }
  }
}

# Both use your `az login`.
provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}

provider "azuread" {}
