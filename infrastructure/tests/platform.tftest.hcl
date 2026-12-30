mock_provider "aws" {}
variables {
  vpc_id                 = "vpc-0123456789abcdef0"
  api_id                 = "sg-0123456789abcdef0"
  alb_id                 = "sg-0123456789abcdef1"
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

run "data_protection" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = aws_db_instance.db.multi_az && !aws_db_instance.db.publicly_accessible && aws_db_instance.db.storage_encrypted && aws_db_instance.db.backup_retention_period == 7 && aws_db_instance.db.manage_master_user_password && aws_secretsmanager_secret_rotation.app.rotation_rules[0].automatically_after_days == 30
    error_message = "Private encrypted multi-AZ database and monthly rotation required."
  }
  assert {
    condition     = length(aws_kms_key.service) == 3 && alltrue([for k in aws_kms_key.service : k.enable_key_rotation && k.rotation_period_in_days == 365]) && aws_s3_bucket_object_lock_configuration.logs.rule[0].default_retention[0].mode == "COMPLIANCE" && aws_s3_account_public_access_block.account.block_public_policy
    error_message = "Enforce rotation and immutable private logs."
  }
  assert {
    condition     = aws_iam_account_password_policy.account.minimum_password_length == 14 && aws_iam_account_password_policy.account.password_reuse_prevention == 24 && aws_iam_account_password_policy.account.max_password_age == 90
    error_message = "Require strong passwords."
  }
}

run "monitoring" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = length(aws_flow_log.destination) == 2 && aws_cloudtrail.account.is_multi_region_trail && aws_cloudtrail.account.enable_log_file_validation && length(aws_cloudwatch_log_metric_filter.event) == 4 && length(aws_cloudwatch_metric_alarm.event) == 4
    error_message = "Audit destinations or alarms missing."
  }
  assert {
    condition     = aws_config_configuration_recorder_status.account.is_enabled && length(aws_config_config_rule.account) == 7 && length(aws_securityhub_standards_subscription.standard) == 2
    error_message = "Missing Config or Security Hub coverage."
  }
  assert {
    condition     = length(aws_guardduty_detector.regional) == 2 && length(aws_guardduty_detector_feature.protection) == 4 && length(aws_cloudwatch_event_target.high) == 2 && alltrue([for r in aws_cloudwatch_event_rule.high : jsondecode(r.event_pattern).detail.severity[0].numeric[1] == 7])
    error_message = "Require both protections and HIGH+ alerts in each region."
  }
}

run "perimeter" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = length(aws_wafv2_web_acl.api) == 2 && aws_wafv2_web_acl.api["CLOUDFRONT"].region == "us-east-1" && alltrue([for acl in aws_wafv2_web_acl.api : length(acl.rule) == 5])
    error_message = "Both endpoints need the managed groups, geo and login rules."
  }
  assert {
    condition     = aws_lb_listener.https.default_action[0].type == "fixed-response" && aws_lb.api.internal == false && aws_lb_listener.https.port == 443 && aws_cloudfront_distribution.api.enabled && aws_vpc_security_group_ingress_rule.https.cidr_ipv4 == null
    error_message = "Require TLS from CloudFront only."
  }
}

run "secure_defaults" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = alltrue([for b in aws_s3_bucket_public_access_block.private : b.block_public_acls && b.block_public_policy && b.ignore_public_acls && b.restrict_public_buckets]) && length(aws_s3_bucket_public_access_block.private) == 4 && aws_db_instance.db.auto_minor_version_upgrade
    error_message = "Protect each bucket and patch PostgreSQL."
  }
  assert {
    condition     = alltrue([for acl in aws_wafv2_web_acl.api : alltrue([for r in acl.rule : one(one(r.statement).rate_based_statement).limit == 1000 && one(one(r.statement).rate_based_statement).evaluation_window_sec == 300 && one(one(one(one(r.statement).rate_based_statement).scope_down_statement).byte_match_statement).search_string == "/api/v1/auth/login" if r.name == "LoginRate"])])
    error_message = "Expected 1000 requests per five minutes on login."
  }
  assert {
    condition     = alltrue([for acl in aws_wafv2_web_acl.api : toset([for r in acl.rule : r.name]) == toset(concat(local.managed, ["Countries", "LoginRate"]))])
    error_message = "WAF rules missing."
  }
}

run "alert_delivery" {
  command = plan
  module {
    source = "./modules/security-baseline/platform"
  }
  assert {
    condition     = toset(keys(aws_sns_topic_subscription.email)) == var.regions && alltrue([for r, s in aws_sns_topic_subscription.email : s.protocol == "email" && s.endpoint == var.alert_email && s.region == r])
    error_message = "Each regional topic needs the security mailbox."
  }
  assert {
    condition     = toset(keys(aws_kms_key.alert)) == var.regions && alltrue([for r, k in aws_kms_key.alert : k.region == r && k.enable_key_rotation && k.rotation_period_in_days == 365])
    error_message = "Each region needs its own rotating key for alerts."
  }
  assert {
    condition     = alltrue([for k in aws_kms_key.alert : toset(flatten([for s in jsondecode(k.policy).Statement : try(s.Principal.Service, [])])) == toset(["events.amazonaws.com", "cloudwatch.amazonaws.com"]) && !strcontains(k.policy, "\"AWS\":\"*\"")])
    error_message = "Only EventBridge and CloudWatch may use the key to publish."
  }
}
