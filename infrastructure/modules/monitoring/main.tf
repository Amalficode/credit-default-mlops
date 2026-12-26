variable "prefix" { type = string }
resource "yandex_logging_group" "control_plane" {
  name             = "${var.prefix}-control-logs"
  retention_period = "72h"
}
output "log_group_id" { value = yandex_logging_group.control_plane.id }
