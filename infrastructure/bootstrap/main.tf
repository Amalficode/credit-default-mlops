variable "state_bucket" { type = string }
module "state" {
  source = "../modules/storage"
  name   = var.state_bucket
}
output "bucket" { value = module.state.bucket }
