terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "vpc_id" {
  description = "VPC hosting the FleetSec API and its load balancer."
  type        = string
  nullable    = false
}

variable "alb_security_group_id" {
  description = "Security group assigned exclusively to the application load balancer."
  type        = string
  nullable    = false
}

resource "aws_security_group" "api" {
  name_prefix = "fleetsec-api-"
  description = "FleetSec API behind the application load balancer"
  vpc_id      = var.vpc_id

  tags = {
    Name = "fleetsec-api"
  }
}

resource "aws_vpc_security_group_ingress_rule" "from_alb" {
  security_group_id            = aws_security_group.api.id
  referenced_security_group_id = var.alb_security_group_id
  description                  = "Allow API traffic from the application load balancer"
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
}

output "api_security_group_id" {
  description = "Security group for the FleetSec API tasks."
  value       = aws_security_group.api.id
}
