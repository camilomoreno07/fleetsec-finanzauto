mock_provider "aws" {}
variables {
  vpc_id      = "vpc-0123456789abcdef0"
  api_id      = "sg-0123456789abcdef0"
  alb_id      = "sg-0123456789abcdef1"
  account     = "123456789012"
  home        = "us-east-1"
  regions     = ["us-east-1", "us-west-2"]
  domain      = "origin.example.com"
  certificate = "arn:aws:acm:us-east-1:123456789012:certificate/11111111-2222-3333-4444-555555555555"
}
run "segmentation" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = length(aws_subnet.layer) == 6 && length(aws_network_acl_rule.database) == 4 && alltrue([for s in aws_subnet.layer : !s.map_public_ip_on_launch])
    error_message = "Expect three private-by-default layers in two zones and a restrictive ACL."
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.database.from_port == 5432 && aws_vpc_security_group_ingress_rule.database.referenced_security_group_id == var.api_id && aws_vpc_security_group_ingress_rule.https.to_port == 443
    error_message = "Only the API reaches PostgreSQL."
  }
}
