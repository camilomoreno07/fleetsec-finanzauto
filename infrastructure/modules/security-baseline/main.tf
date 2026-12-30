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

variable "platform" {
  description = "Optional full baseline for a dedicated 10.40.0.0/16 VPC in the provider region."
  type = object({
    viewer_certificate     = string
    viewer_domain          = string
    cloudfront_prefix_list = string
    rotation_lambda        = string
    account                = string
    home                   = string
    domain                 = string
    certificate            = string
    alert_email            = string
    regions                = optional(set(string))
  })
  default = null
}
module "platform" {
  count                  = var.platform == null ? 0 : 1
  source                 = "./platform"
  vpc_id                 = var.vpc_id
  api_id                 = aws_security_group.api.id
  alb_id                 = var.alb_security_group_id
  account                = var.platform.account
  rotation_lambda        = var.platform.rotation_lambda
  cloudfront_prefix_list = var.platform.cloudfront_prefix_list
  viewer_certificate     = var.platform.viewer_certificate
  viewer_domain          = var.platform.viewer_domain
  home                   = var.platform.home
  certificate            = var.platform.certificate
  domain                 = var.platform.domain
  alert_email            = var.platform.alert_email
  regions                = var.platform.regions
}

output "api_task_role_arn" {
  value = one(module.platform[*].api_task_role_arn)
}
output "api_target_group_arn" {
  value = one(module.platform[*].target_group_arn)
}
