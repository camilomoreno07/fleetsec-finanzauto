resource "aws_vpc" "local" {
  enable_dns_hostnames = true
  cidr_block           = "10.40.0.0/16"
}

resource "aws_security_group" "alb" {
  name        = "fleetsec-local-alb"
  description = "Source group for the local API plan"
  vpc_id      = aws_vpc.local.id
}

module "security_baseline" {
  source                = "../../modules/security-baseline"
  vpc_id                = aws_vpc.local.id
  alb_security_group_id = aws_security_group.alb.id
  platform = {
    viewer_certificate     = "arn:aws:acm:us-east-1:123456789012:certificate/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    viewer_domain          = "api.example.com"
    cloudfront_prefix_list = "pl-0123456789abcdef0"
    rotation_lambda        = "arn:aws:lambda:us-east-1:123456789012:function:fleetsec-rotate"
    account                = "123456789012"
    home                   = "us-east-1"
    regions                = ["us-east-1", "us-west-2"]
    domain                 = "origin.example.com"
    alert_email            = "security@example.com"
    certificate            = "arn:aws:acm:us-east-1:123456789012:certificate/11111111-2222-3333-4444-555555555555"
  }
}
