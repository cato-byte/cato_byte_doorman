variable "name" {
  description = "Name of the application. Every resource starts with it."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}[a-z0-9]$", var.name))
    error_message = "Use 3 to 20 characters: a-z, 0-9 and -, starting with a letter."
  }
}

variable "region" {
  description = "AWS region, such as eu-west-3."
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
  description = "Memory of the application, in GB. It gets a quarter as many processor cores."
  type        = number
  default     = 2
  validation {
    condition     = contains([1, 2, 4], var.memory)
    error_message = "Use 1, 2 or 4."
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

variable "password_variable" {
  description = "Environment variable that receives the password of the database."
  type        = string
  default     = "DATABASE_PASSWORD"
}

variable "administrators" {
  description = "E-mail addresses that receive the role administrator."
  type        = set(string)
}

variable "readers" {
  description = "E-mail addresses that receive the role reader."
  type        = set(string)
  default     = []
}

variable "gateway_image" {
  description = "Container image of the sign-in gateway."
  type        = string
}
