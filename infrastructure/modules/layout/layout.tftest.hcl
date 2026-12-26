variables {
  admin_cidr  = "192.0.2.1/32"
  environment = "staging"
}
run "cpu_default" {
  command = plan
  assert {
    condition     = length(output.pools) == 1 && !output.pools["cpu-a"].gpu && length(output.subnets) == 1
    error_message = "Staging must default to one CPU pool."
  }
}
run "gpu_opt_in" {
  command = plan
  variables { enable_gpu = true }
  assert {
    condition     = length(output.pools) == 2 && output.pools["gpu-a"].gpu && output.pools["gpu-a"].cores == 8
    error_message = "GPU pool missing."
  }
}
run "production" {
  command = plan
  variables { environment = "production" }
  assert {
    condition     = length(output.subnets) == 3 && length(output.pools) == 3 && output.pods != run.cpu_default.pods && output.services != run.cpu_default.services && length(setintersection(values(output.subnets), values(run.cpu_default.subnets))) == 0
    error_message = "Expected isolated subnets across three zones."
  }
}
run "reject_global_admin" {
  command = plan
  variables { admin_cidr = "0.0.0.0/0" }
  expect_failures = [var.admin_cidr]
}
run "reject_typo" {
  command = plan
  variables { environment = "prod" }
  expect_failures = [var.environment]
}
