mock_provider "yandex" {}
variables {
  cloud_id    = "b1g00000000000000000"
  folder_id   = "b1g11111111111111111"
  project     = "creditsample"
  admin_cidr  = "192.0.2.1/32"
  environment = "staging"
}
run "cpu" {
  command = plan
  assert {
    condition     = length(output.node_pools) == 1 && output.node_pools[0] == "cpu-a" && output.model_bucket == "creditsample-staging-models"
    error_message = "CPU staging configuration mismatch."
  }
}
run "gpu" {
  command = plan
  variables { enable_gpu = true }
  assert {
    condition     = length(output.node_pools) == 2 && contains(output.node_pools, "gpu-a")
    error_message = "GPU pool was not configured."
  }
}
run "prod" {
  command = plan
  variables { environment = "production" }
  assert {
    condition     = length(output.node_pools) == 3 && output.model_bucket != run.cpu.model_bucket
    error_message = "Production and staging are not separated."
  }
}
