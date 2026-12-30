locals {
  rules = toset([
    "CLOUD_TRAIL_ENABLED",
    "ENCRYPTED_VOLUMES",
    "S3_BUCKET_PUBLIC_READ_PROHIBITED",
    "GUARDDUTY_ENABLED_CENTRALIZED",
    "IAM_PASSWORD_POLICY",
    "ROOT_ACCOUNT_MFA_ENABLED",
    "IAM_ROOT_ACCESS_KEY_CHECK",
  ])
}
resource "aws_iam_service_linked_role" "config" {
  aws_service_name = "config.amazonaws.com"
}
resource "aws_config_configuration_recorder" "account" {
  name     = "fleetsec"
  role_arn = aws_iam_service_linked_role.config.arn
  recording_group {
    all_supported                 = true
    include_global_resource_types = true
  }
}
resource "aws_config_delivery_channel" "account" {
  name           = "fleetsec"
  s3_bucket_name = aws_s3_bucket.store["config"].id
  s3_key_prefix  = "config"
  s3_kms_key_arn = aws_kms_key.service["s3"].arn
  depends_on     = [aws_config_configuration_recorder.account, aws_s3_bucket_policy.logs]
}
resource "aws_config_configuration_recorder_status" "account" {
  name       = aws_config_configuration_recorder.account.name
  is_enabled = true
  depends_on = [aws_config_delivery_channel.account]
}
resource "aws_config_config_rule" "account" {
  for_each = local.rules
  name     = each.value == "CLOUD_TRAIL_ENABLED" ? "cloudtrail-enabled" : lower(replace(each.value, "_", "-"))
  source {
    owner             = "AWS"
    source_identifier = each.value
  }
  input_parameters = each.value == "IAM_PASSWORD_POLICY" ? jsonencode({ MinimumPasswordLength = "14", MaxPasswordAge = "90", PasswordReusePrevention = "24" }) : null
  depends_on       = [aws_config_configuration_recorder_status.account]
}
resource "aws_securityhub_account" "account" {
  enable_default_standards = false
  depends_on               = [aws_config_configuration_recorder_status.account]
}
resource "aws_securityhub_standards_subscription" "standard" {
  for_each      = toset(["aws-foundational-security-best-practices/v/1.0.0", "cis-aws-foundations-benchmark/v/1.4.0"])
  standards_arn = "arn:aws:securityhub:${var.home}::standards/${each.key}"
  depends_on    = [aws_securityhub_account.account]
}
