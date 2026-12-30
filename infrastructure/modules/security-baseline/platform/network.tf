locals {
  zones  = ["a", "b"]
  layers = { public = 0, app = 2, data = 4 }
  subnets = merge([for layer, offset in local.layers : {
    for i, zone in local.zones : "${layer}-${zone}" => {
      zone = "${var.home}${zone}", cidr = cidrsubnet("10.40.0.0/16", 8, offset + i)
    }
  }]...)
}
resource "aws_subnet" "layer" {
  for_each                = local.subnets
  vpc_id                  = var.vpc_id
  availability_zone       = each.value.zone
  cidr_block              = each.value.cidr
  map_public_ip_on_launch = false
  tags                    = { Name = "fleetsec-${each.key}" }
}
resource "aws_internet_gateway" "public" {
  vpc_id = var.vpc_id
}
resource "aws_route_table" "public" {
  vpc_id = var.vpc_id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.public.id
  }
}
resource "aws_route_table_association" "public" {
  for_each       = toset(local.zones)
  subnet_id      = aws_subnet.layer["public-${each.key}"].id
  route_table_id = aws_route_table.public.id
}
resource "aws_network_acl" "data" {
  vpc_id     = var.vpc_id
  subnet_ids = [for z in local.zones : aws_subnet.layer["data-${z}"].id]
}
# Stateless return traffic needs the client's ephemeral port range.
resource "aws_network_acl_rule" "database" {
  for_each       = { for i, key in ["in-a", "in-b", "out-a", "out-b"] : key => i }
  network_acl_id = aws_network_acl.data.id
  egress         = each.value >= 2
  protocol       = "tcp"
  rule_action    = "allow"
  rule_number    = 100 + each.value
  cidr_block     = local.subnets["app-${local.zones[each.value % 2]}"].cidr
  from_port      = each.value >= 2 ? 1024 : 5432
  to_port        = each.value >= 2 ? 65535 : 5432
}
resource "aws_security_group" "database" {
  name_prefix = "fleetsec-data-"
  description = "PostgreSQL for API tasks"
  vpc_id      = var.vpc_id
}
resource "aws_vpc_security_group_ingress_rule" "https" {
  security_group_id = var.alb_id
  description       = "TLS at application load balancer"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  prefix_list_id    = var.cloudfront_prefix_list
}
resource "aws_vpc_security_group_egress_rule" "api" {
  security_group_id            = var.alb_id
  referenced_security_group_id = var.api_id
  description                  = "HTTP from ALB to API"
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}
resource "aws_vpc_security_group_egress_rule" "database" {
  security_group_id            = var.api_id
  referenced_security_group_id = aws_security_group.database.id
  description                  = "PostgreSQL only"
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}
resource "aws_vpc_security_group_ingress_rule" "database" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = var.api_id
  description                  = "Only API tasks"
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

# Adopt only the default group of the dedicated FleetSec VPC.
resource "aws_default_security_group" "closed" {
  vpc_id = var.vpc_id
}
