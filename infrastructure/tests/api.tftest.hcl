mock_provider "aws" {}

variables {
  vpc_id                = "vpc-0123456789abcdef0"
  alb_security_group_id = "sg-0123456789abcdef0"
}

run "api_from_alb_only" {
  command = apply

  module {
    source = "./modules/security-baseline"
  }

  assert {
    condition = (
      aws_security_group.api.vpc_id == var.vpc_id &&
      output.api_security_group_id == aws_security_group.api.id &&
      aws_vpc_security_group_ingress_rule.from_alb.security_group_id == aws_security_group.api.id
    )
    error_message = "The rule must target the API group in the selected VPC."
  }

  assert {
    condition = (
      aws_vpc_security_group_ingress_rule.from_alb.referenced_security_group_id == var.alb_security_group_id &&
      aws_vpc_security_group_ingress_rule.from_alb.ip_protocol == "tcp" &&
      aws_vpc_security_group_ingress_rule.from_alb.from_port == 8000 &&
      aws_vpc_security_group_ingress_rule.from_alb.to_port == 8000 &&
      aws_vpc_security_group_ingress_rule.from_alb.cidr_ipv4 == null &&
      aws_vpc_security_group_ingress_rule.from_alb.cidr_ipv6 == null
    )
    error_message = "Only the ALB may reach the API on TCP 8000."
  }
}
