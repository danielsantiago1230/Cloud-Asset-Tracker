variable "location" {
  description = "Azure region"
  type        = string
  default     = "canadacentral"
}

variable "resource_group_name" {
  description = "Azure resource group name"
  type        = string
}

variable "container_registry_name" {
  description = "Azure Container Registry name"
  type        = string
}

variable "managed_identity_name" {
  description = "User-assigned managed identity name"
  type        = string
}

variable "container_app_environment_name" {
  description = "Container Apps Environment name"
  type        = string
}

variable "container_app_name" {
  description = "Container App name"
  type        = string
}

variable "image_name" {
  description = "Container image repository name"
  type        = string
  default     = "cloud-asset-tracker"
}

variable "image_tag" {
  description = "Container image version"
  type        = string
}

variable "allowed_ip_address" {
  description = "Allowed public IP address in CIDR notation"
  type        = string
  sensitive   = true
}