variable "environment" { type = string }
variable "admin_cidr" { type = string }
variable "project" {
  type = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,10}[a-z0-9]$", var.project))
    error_message = "Идентификатор проекта должен содержать 4–12 символов, начинаться с буквы и заканчиваться буквой или цифрой."
  }
}
variable "enable_gpu" {
  type    = bool
  default = false
}
locals {
  prefix = "${var.project}-${var.environment}"
}
module "layout" {
  source      = "./modules/layout"
  environment = var.environment
  admin_cidr  = var.admin_cidr
  enable_gpu  = var.enable_gpu
}
module "network" {
  source   = "./modules/network"
  prefix   = local.prefix
  subnets  = module.layout.subnets
  pods     = module.layout.pods
  services = module.layout.services
  admin    = module.layout.admin
}
module "storage" {
  source = "./modules/storage"
  name   = "${local.prefix}-models"
}
module "monitoring" {
  source = "./modules/monitoring"
  prefix = local.prefix
}
module "kubernetes" {
  source        = "./modules/kubernetes"
  prefix        = local.prefix
  folder_id     = var.folder_id
  subnets       = module.network.subnets
  pods          = module.layout.pods
  services      = module.layout.services
  network_id    = module.network.network_id
  master_groups = module.network.master_groups
  node_groups   = module.network.node_groups
  pools         = module.layout.pools
  logs          = module.monitoring.log_group_id
}
output "cluster_id" { value = module.kubernetes.cluster_id }
output "node_pools" { value = module.kubernetes.pool_names }
output "model_bucket" { value = module.storage.bucket }
output "control_logs" { value = module.monitoring.log_group_id }
