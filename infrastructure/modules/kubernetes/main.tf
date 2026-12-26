variable "prefix" { type = string }
variable "folder_id" { type = string }
variable "network_id" { type = string }
variable "subnets" { type = map(string) }
variable "pods" { type = string }
variable "services" { type = string }
variable "master_groups" { type = list(string) }
variable "node_groups" { type = list(string) }
variable "logs" { type = string }
variable "pools" {
  type = map(object({ zone = string, platform = string, cores = number, memory = number, gpu = bool, disk = number }))
}
resource "yandex_iam_service_account" "control" {
  name = "${var.prefix}-control"
}
resource "yandex_iam_service_account" "worker" {
  name = "${var.prefix}-worker"
}
resource "yandex_resourcemanager_folder_iam_member" "control" {
  for_each  = toset(["k8s.clusters.agent", "vpc.publicAdmin", "logging.writer"])
  folder_id = var.folder_id
  role      = each.value
  member    = "serviceAccount:${yandex_iam_service_account.control.id}"
}
resource "yandex_resourcemanager_folder_iam_member" "worker" {
  folder_id = var.folder_id
  role      = "container-registry.images.puller"
  member    = "serviceAccount:${yandex_iam_service_account.worker.id}"
}
resource "yandex_kubernetes_cluster" "scoring" {
  depends_on              = [yandex_resourcemanager_folder_iam_member.control, yandex_resourcemanager_folder_iam_member.worker]
  name                    = var.prefix
  network_id              = var.network_id
  service_account_id      = yandex_iam_service_account.control.id
  node_service_account_id = yandex_iam_service_account.worker.id
  release_channel         = "STABLE"
  network_policy_provider = "CALICO"
  cluster_ipv4_range      = var.pods
  service_ipv4_range      = var.services
  master {
    public_ip          = true
    security_group_ids = var.master_groups
    dynamic "master_location" {
      for_each = var.subnets
      content {
        zone      = master_location.key
        subnet_id = master_location.value
      }
    }
    master_logging {
      enabled                    = true
      log_group_id               = var.logs
      kube_apiserver_enabled     = true
      audit_enabled              = true
      events_enabled             = true
      cluster_autoscaler_enabled = true
    }
  }
}
resource "yandex_kubernetes_node_group" "pool" {
  for_each    = var.pools
  name        = "${var.prefix}-${each.key}"
  cluster_id  = yandex_kubernetes_cluster.scoring.id
  node_labels = { workload = each.value.gpu ? "gpu" : "cpu" }
  node_taints = each.value.gpu ? ["dedicated=gpu:NoSchedule"] : []
  allocation_policy {
    location { zone = each.value.zone }
  }
  scale_policy {
    fixed_scale { size = 1 }
  }
  instance_template {
    platform_id = each.value.platform
    resources {
      cores  = each.value.cores
      memory = each.value.memory
      gpus   = each.value.gpu ? 1 : null
    }
    dynamic "gpu_settings" {
      for_each = each.value.gpu ? [1] : []
      content { gpu_environment = "runc_drivers_cuda" }
    }
    boot_disk {
      size = each.value.disk
      type = "network-ssd"
    }
    network_interface {
      nat                = false
      subnet_ids         = [var.subnets[each.value.zone]]
      security_group_ids = var.node_groups
    }
    container_runtime { type = "containerd" }
  }
}
output "cluster_id" { value = yandex_kubernetes_cluster.scoring.id }
output "pool_names" { value = keys(yandex_kubernetes_node_group.pool) }
