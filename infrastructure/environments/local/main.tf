resource "aws_vpc" "local" {
  cidr_block = "10.40.0.0/16"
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
}
