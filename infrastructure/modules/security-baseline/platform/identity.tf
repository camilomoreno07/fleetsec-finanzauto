resource "aws_iam_account_password_policy" "account" {
  minimum_password_length      = 14
  max_password_age             = 90
  password_reuse_prevention    = 24
  require_lowercase_characters = true
  require_uppercase_characters = true
  require_numbers              = true
  require_symbols              = true
}
resource "aws_secretsmanager_secret" "app" {
  name       = "fleetsec/database/api"
  kms_key_id = aws_kms_key.service["ecs"].arn
}
resource "aws_secretsmanager_secret_rotation" "app" {
  secret_id           = aws_secretsmanager_secret.app.id
  rotation_lambda_arn = var.rotation_lambda
  rotate_immediately  = false
  rotation_rules {
    automatically_after_days = 30
  }
}
resource "aws_iam_role" "api" {
  name = "fleetsec-api-task"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" }, Action = "sts:AssumeRole", Condition = { StringEquals = { "aws:SourceAccount" = var.account } } }]
  })
}
resource "aws_iam_role_policy" "api" {
  role = aws_iam_role.api.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = aws_secretsmanager_secret.app.arn },
      { Effect = "Allow", Action = "kms:Decrypt", Resource = aws_kms_key.service["ecs"].arn,
      Condition = { StringEquals = { "kms:ViaService" = "secretsmanager.${var.home}.amazonaws.com", "kms:EncryptionContext:SecretARN" = aws_secretsmanager_secret.app.arn } } }
    ]
  })
}
resource "aws_security_group" "secrets" {
  vpc_id      = var.vpc_id
  description = "Private Secrets Manager interface"
}
resource "aws_vpc_security_group_ingress_rule" "secrets" {
  security_group_id            = aws_security_group.secrets.id
  referenced_security_group_id = var.api_id
  description                  = "TLS from API"
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}
resource "aws_vpc_security_group_egress_rule" "secrets" {
  security_group_id            = var.api_id
  referenced_security_group_id = aws_security_group.secrets.id
  description                  = "TLS to Secrets Manager"
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}
resource "aws_vpc_endpoint" "secrets" {
  vpc_id              = var.vpc_id
  service_name        = "com.amazonaws.${var.home}.secretsmanager"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [for z in local.zones : aws_subnet.layer["app-${z}"].id]
  security_group_ids  = [aws_security_group.secrets.id]
}
output "api_task_role_arn" {
  value = aws_iam_role.api.arn
}
