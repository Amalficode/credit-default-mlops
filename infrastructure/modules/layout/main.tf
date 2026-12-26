variable "environment" {
  type = string
  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "Допускаются staging и production."
  }
}
variable "enable_gpu" {
  type    = bool
  default = false
}
variable "admin_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && endswith(var.admin_cidr, "/32") && var.admin_cidr != "0.0.0.0/32"
    error_message = "Для API укажите один известный адрес IPv4 с маской /32."
  }
}
locals {
  prod    = var.environment == "production"
  zones   = local.prod ? ["ru-central1-a", "ru-central1-b", "ru-central1-d"] : ["ru-central1-a"]
  subnets = { for i, z in local.zones : z => cidrsubnet(local.prod ? "10.30.0.0/16" : "10.20.0.0/16", 8, i) }
  cpu = { for z in local.zones : "cpu-${substr(z, -1, 1)}" => {
    zone = z, platform = "standard-v3", cores = 2, memory = 4, gpu = false, disk = 64
  } }
  gpu = var.enable_gpu ? { "gpu-a" = {
    zone = "ru-central1-a", platform = "gpu-standard-v3", cores = 8, memory = 96, gpu = true, disk = 128
  } } : {}
}
output "subnets" { value = local.subnets }
output "pools" { value = merge(local.cpu, local.gpu) }
output "admin" { value = var.admin_cidr }
output "pods" { value = local.prod ? "10.97.0.0/16" : "10.96.0.0/16" }
output "services" { value = local.prod ? "10.113.0.0/16" : "10.112.0.0/16" }
