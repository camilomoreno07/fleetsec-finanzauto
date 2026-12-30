locals {
  writers = { trail = "cloudtrail.amazonaws.com", flow = "vpc-flow-logs.amazonaws.com" }
  events = {
    RootLogin           = "{ ($.eventName = ConsoleLogin) && ($.userIdentity.type = Root) }"
    IAMChange           = "{ ($.eventSource = \"iam.amazonaws.com\") && ($.readOnly IS FALSE) }"
    SecurityGroupChange = "{ ($.eventSource = \"ec2.amazonaws.com\") && ($.eventName = \"*SecurityGroup*\") && ($.readOnly IS FALSE) }"
    RotationDisabled    = "{ $.eventName = DisableKeyRotation }"
  }
  delivery = {
    logs = {
      trail = "cloudtrail.amazonaws.com"
    }
    flow   = { flow = "delivery.logs.amazonaws.com" }
    config = { config = "config.amazonaws.com" }
  }
}
resource "aws_s3_bucket_policy" "logs" {
  for_each = local.delivery
  bucket   = aws_s3_bucket.store[each.key].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = flatten([for name, service in each.value : [
      {
        Effect    = "Allow", Principal = { Service = service }
        Action    = ["s3:GetBucketAcl", "s3:ListBucket"]
        Resource  = aws_s3_bucket.store[each.key].arn
        Condition = { StringEquals = { "aws:SourceAccount" = var.account } }
      },
      {
        Effect    = "Allow", Principal = { Service = service }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.store[each.key].arn}/${name}/AWSLogs/${var.account}/*"
        Condition = { StringEquals = { "aws:SourceAccount" = var.account, "s3:x-amz-acl" = "bucket-owner-full-control" } }
      }
    ]])
  })
}
resource "aws_cloudwatch_log_group" "audit" {
  for_each          = local.writers
  name              = "/fleetsec/${each.key}"
  retention_in_days = 365
}
resource "aws_iam_role" "writer" {
  for_each = local.writers
  name     = "fleetsec-${each.key}"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = each.value }
  }] })
}
resource "aws_iam_role_policy" "writer" {
  for_each = local.writers
  role     = aws_iam_role.writer[each.key].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect   = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"]
    Resource = "${aws_cloudwatch_log_group.audit[each.key].arn}:log-stream:*"
  }] })
}
resource "aws_flow_log" "destination" {
  for_each             = toset(["s3", "cloud-watch-logs"])
  vpc_id               = var.vpc_id
  traffic_type         = "ALL"
  log_destination_type = each.key
  log_destination      = each.key == "s3" ? "${aws_s3_bucket.store["flow"].arn}/flow/" : aws_cloudwatch_log_group.audit["flow"].arn
  iam_role_arn         = each.key == "s3" ? null : aws_iam_role.writer["flow"].arn
  depends_on           = [aws_s3_bucket_policy.logs, aws_iam_role_policy.writer]
}
resource "aws_cloudtrail" "account" {
  name                          = "fleetsec"
  s3_bucket_name                = aws_s3_bucket.store["logs"].id
  s3_key_prefix                 = "trail"
  kms_key_id                    = aws_kms_key.service["s3"].arn
  enable_logging                = true
  is_multi_region_trail         = true
  include_global_service_events = true
  enable_log_file_validation    = true
  cloud_watch_logs_group_arn    = "${aws_cloudwatch_log_group.audit["trail"].arn}:*"
  cloud_watch_logs_role_arn     = aws_iam_role.writer["trail"].arn
  depends_on                    = [aws_s3_bucket_policy.logs, aws_iam_role_policy.writer, aws_s3_bucket_object_lock_configuration.logs]
}
resource "aws_cloudwatch_log_metric_filter" "event" {
  for_each       = local.events
  name           = each.key
  pattern        = each.value
  log_group_name = aws_cloudwatch_log_group.audit["trail"].name
  metric_transformation {
    name      = each.key
    namespace = "FleetSec/Audit"
    value     = "1"
  }
}
resource "aws_cloudwatch_metric_alarm" "event" {
  for_each            = local.events
  alarm_name          = "FleetSec-${each.key}"
  namespace           = "FleetSec/Audit"
  metric_name         = aws_cloudwatch_log_metric_filter.event[each.key].name
  statistic           = "Sum"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  period              = 60
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alert[var.home].arn]
}
