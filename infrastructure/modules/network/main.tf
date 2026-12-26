variable "prefix" { type = string }
variable "subnets" { type = map(string) }
variable "pods" { type = string }
variable "services" { type = string }
variable "admin" { type = string }

resource "yandex_vpc_network" "net" {
  name = var.prefix
}
resource "yandex_vpc_gateway" "nat" {
  name = "${var.prefix}-nat"
  shared_egress_gateway {}
}
resource "yandex_vpc_route_table" "out" {
  network_id = yandex_vpc_network.net.id
  name       = "${var.prefix}-routes"
  static_route {
    destination_prefix = "0.0.0.0/0"
    gateway_id         = yandex_vpc_gateway.nat.id
  }
}
resource "yandex_vpc_subnet" "zones" {
  for_each       = var.subnets
  name           = "${var.prefix}-${each.key}"
  zone           = each.key
  network_id     = yandex_vpc_network.net.id
  v4_cidr_blocks = [each.value]
  route_table_id = yandex_vpc_route_table.out.id
}
resource "yandex_vpc_security_group" "shared" {
  name       = "${var.prefix}-internal"
  network_id = yandex_vpc_network.net.id
  ingress {
    protocol          = "ANY"
    from_port         = 0
    to_port           = 65535
    predefined_target = "self_security_group"
  }
  egress {
    protocol          = "ANY"
    from_port         = 0
    to_port           = 65535
    predefined_target = "self_security_group"
  }
  ingress {
    protocol          = "TCP"
    from_port         = 0
    to_port           = 65535
    predefined_target = "loadbalancer_healthchecks"
  }
  ingress {
    protocol       = "ICMP"
    v4_cidr_blocks = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
  }
}
resource "yandex_vpc_security_group" "master" {
  name       = "${var.prefix}-api"
  network_id = yandex_vpc_network.net.id
  dynamic "ingress" {
    for_each = toset(["443", "6443"])
    content {
      protocol       = "TCP"
      port           = tonumber(ingress.value)
      v4_cidr_blocks = [var.admin]
    }
  }
  egress {
    protocol       = "TCP"
    port           = 4443
    v4_cidr_blocks = [var.pods]
  }
  egress {
    protocol       = "UDP"
    port           = 123
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "yandex_vpc_security_group" "nodes" {
  name       = "${var.prefix}-workers"
  network_id = yandex_vpc_network.net.id
  ingress {
    protocol       = "ANY"
    from_port      = 0
    to_port        = 65535
    v4_cidr_blocks = [var.pods, var.services]
  }
  egress {
    protocol       = "ANY"
    from_port      = 0
    to_port        = 65535
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}
output "network_id" { value = yandex_vpc_network.net.id }
output "subnets" { value = { for zone, subnet in yandex_vpc_subnet.zones : zone => subnet.id } }
output "master_groups" { value = [yandex_vpc_security_group.shared.id, yandex_vpc_security_group.master.id] }
output "node_groups" { value = [yandex_vpc_security_group.shared.id, yandex_vpc_security_group.nodes.id] }
