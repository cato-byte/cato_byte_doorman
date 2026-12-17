variable "name" {
  description = "Name of the application. Every resource starts with it."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}[a-z0-9]$", var.name))
    error_message = "Use 3 to 20 characters: a-z, 0-9 and -, starting with a letter."
  }
}

variable "region" {
  description = "Azure region, such as westeurope."
  type        = string
}

variable "subscription_id" {
  description = "Azure subscription that pays for the resources."
  type        = string
}

variable "image" {
  description = "Container image of the application."
  type        = string
}

variable "port" {
  description = "Port where the application listens."
  type        = number
}

variable "memory" {
  description = "Memory of the application, in GB. It gets half as many processor cores."
  type        = number
  default     = 2
  validation {
    condition     = contains([0.5, 1, 2, 4], var.memory)
    error_message = "Use 0.5, 1, 2 or 4."
  }
}

variable "environment" {
  description = <<-TEXT
    Environment variables of the application. These words are replaced by their value:
    {database_host}, {database_name}, {database_user}, {issuer} and {audience}.
  TEXT
  type        = map(string)
  default     = {}
}

variable "administrators" {
  description = "Work accounts that receive the role administrator."
  type        = set(string)
}

variable "readers" {
  description = "Work accounts that receive the role reader."
  type        = set(string)
  default     = []
}

variable "gateway_image" {
  description = "Container image of the sign-in gateway."
  type        = string
}
