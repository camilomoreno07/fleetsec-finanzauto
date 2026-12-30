data "aws_regions" "enabled" {
  count       = var.regions == null ? 1 : 0
  all_regions = false
}
locals {
  enabled  = var.regions == null ? toset(data.aws_regions.enabled[0].names) : var.regions
  features = setproduct(local.enabled, toset(["S3_DATA_EVENTS", "EBS_MALWARE_PROTECTION"]))
}
resource "aws_guardduty_detector" "regional" {
  for_each = local.enabled
  region   = each.key
  enable   = true
}
resource "aws_guardduty_detector_feature" "protection" {
  for_each    = { for pair in local.features : join("/", pair) => pair }
  region      = each.value[0]
  detector_id = aws_guardduty_detector.regional[each.value[0]].id
  name        = each.value[1]
  status      = "ENABLED"
}
# A topic and its key must share a region. The AWS managed SNS key cannot be
# used because its policy does not admit EventBridge or CloudWatch.
resource "aws_kms_key" "alert" {
  for_each                = local.enabled
  region                  = each.key
  description             = "FleetSec alerts"
  enable_key_rotation     = true
  rotation_period_in_days = 365
  deletion_window_in_days = 30
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.key_admin,
      { Sid = "EventBridge", Effect = "Allow", Principal = { Service = "events.amazonaws.com" }, Action = ["kms:GenerateDataKey*", "kms:Decrypt"], Resource = "*" },
      { Sid = "CloudWatch", Effect = "Allow", Principal = { Service = "cloudwatch.amazonaws.com" }, Action = ["kms:GenerateDataKey*", "kms:Decrypt"], Resource = "*",
      Condition = { StringEquals = { "aws:SourceAccount" = var.account } } }
    ]
  })
}
resource "aws_sns_topic" "alert" {
  for_each          = local.enabled
  region            = each.key
  name              = "fleetsec-security"
  kms_master_key_id = aws_kms_key.alert[each.key].arn
}
# Each regional subscription must be confirmed from the mailbox.
resource "aws_sns_topic_subscription" "email" {
  for_each  = local.enabled
  region    = each.key
  topic_arn = aws_sns_topic.alert[each.key].arn
  protocol  = "email"
  endpoint  = var.alert_email
}
resource "aws_cloudwatch_event_rule" "high" {
  for_each = local.enabled
  region   = each.key
  name     = "fleetsec-high"
  event_pattern = jsonencode({
    source        = ["aws.guardduty"]
    "detail-type" = ["GuardDuty Finding"]
    detail        = { severity = [{ numeric = [">=", 7] }] }
  })
}
resource "aws_sns_topic_policy" "delivery" {
  for_each = local.enabled
  region   = each.key
  arn      = aws_sns_topic.alert[each.key].arn
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Principal = { Service = "events.amazonaws.com" }, Action = "sns:Publish", Resource = aws_sns_topic.alert[each.key].arn },
    { Effect = "Allow", Principal = { Service = "cloudwatch.amazonaws.com" }, Action = "sns:Publish", Resource = aws_sns_topic.alert[each.key].arn, Condition = { StringEquals = { "aws:SourceAccount" = var.account } } }
  ] })
}
resource "aws_cloudwatch_event_target" "high" {
  for_each   = local.enabled
  region     = each.key
  rule       = aws_cloudwatch_event_rule.high[each.key].name
  arn        = aws_sns_topic.alert[each.key].arn
  depends_on = [aws_sns_topic_policy.delivery]
}
