variable "name" {
  type = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,61}[a-z0-9]$", var.name))
    error_message = "Имя бакета должно содержать от 3 до 63 строчных латинских букв, цифр или дефисов и начинаться с буквы."
  }
}
resource "yandex_storage_bucket" "private" {
  bucket        = var.name
  force_destroy = false
  anonymous_access_flags {
    read        = false
    list        = false
    config_read = false
  }
  versioning { enabled = true }
}
output "bucket" { value = yandex_storage_bucket.private.bucket }
