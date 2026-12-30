locals {
  managed = ["AWSManagedRulesSQLiRuleSet", "AWSManagedRulesKnownBadInputsRuleSet", "AWSManagedRulesCommonRuleSet"]
}
resource "aws_wafv2_web_acl" "api" {
  for_each = { CLOUDFRONT = "us-east-1", REGIONAL = var.home }
  region   = each.value
  scope    = each.key
  name     = "fleetsec-${lower(each.key)}"
  default_action {
    allow {}
  }
  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "FleetSec-${each.key}"
    sampled_requests_enabled   = false
  }
  rule {
    name     = "Countries"
    priority = 0
    action {
      block {}
    }
    statement {
      not_statement {
        statement {
          geo_match_statement {
            country_codes = ["CO", "PE", "US"]
            dynamic "forwarded_ip_config" {
              for_each = each.key == "REGIONAL" ? [1] : []
              content {
                header_name       = "X-FleetSec-IP"
                fallback_behavior = "NO_MATCH"
              }
            }
          }
        }
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "Countries"
      sampled_requests_enabled   = false
    }
  }
  rule {
    name     = "LoginRate"
    priority = 1
    action {
      block {}
    }
    statement {
      rate_based_statement {
        limit                 = 1000
        evaluation_window_sec = 300
        aggregate_key_type    = each.key == "REGIONAL" ? "FORWARDED_IP" : "IP"
        dynamic "forwarded_ip_config" {
          for_each = each.key == "REGIONAL" ? [1] : []
          content {
            header_name       = "X-FleetSec-IP"
            fallback_behavior = "MATCH"
          }
        }
        scope_down_statement {
          byte_match_statement {
            field_to_match {
              uri_path {}
            }
            positional_constraint = "STARTS_WITH"
            search_string         = "/api/v1/auth/login"
            text_transformation {
              priority = 0
              type     = "URL_DECODE"
            }
            text_transformation {
              priority = 1
              type     = "NORMALIZE_PATH"
            }
          }
        }
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "LoginRate"
      sampled_requests_enabled   = false
    }
  }
  dynamic "rule" {
    for_each = local.managed
    content {
      name     = rule.value
      priority = rule.key + 2
      override_action {
        none {}
      }
      statement {
        managed_rule_group_statement {
          name        = rule.value
          vendor_name = "AWS"
          dynamic "rule_action_override" {
            for_each = rule.value == "AWSManagedRulesCommonRuleSet" ? ["SizeRestrictions_BODY"] : []
            content {
              name = rule_action_override.value
              action_to_use {
                count {}
              }
            }
          }
        }
      }
      visibility_config {
        cloudwatch_metrics_enabled = true
        metric_name                = rule.value
        sampled_requests_enabled   = false
      }
    }
  }
}
