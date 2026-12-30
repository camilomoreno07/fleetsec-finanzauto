resource "aws_lb" "api" {
  name                       = "fleetsec"
  internal                   = false
  load_balancer_type         = "application"
  drop_invalid_header_fields = true
  enable_deletion_protection = true
  security_groups            = [var.alb_id]
  subnets                    = [for z in local.zones : aws_subnet.layer["public-${z}"].id]
  depends_on                 = [aws_route_table_association.public]
}
resource "aws_lb_target_group" "api" {
  target_type = "ip"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  health_check {
    path = "/health"
  }
}
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.api.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate
  default_action {
    type = "fixed-response"
    fixed_response {
      content_type = "text/plain"
      status_code  = "403"
    }
  }
}
# The AWS origin-facing prefix list is shared by all distributions.
resource "terraform_data" "origin" {
  input = sensitive(sha256("${uuid()}${uuid()}"))
  lifecycle {
    ignore_changes = [input]
  }
}
resource "aws_lb_listener_rule" "distribution" {
  listener_arn = aws_lb_listener.https.arn
  priority     = 10
  condition {
    http_header {
      http_header_name = "X-FleetSec-Origin"
      values           = [sensitive(terraform_data.origin.output)]
    }
  }
  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}
resource "aws_wafv2_web_acl_association" "regional" {
  resource_arn = aws_lb.api.arn
  web_acl_arn  = aws_wafv2_web_acl.api["REGIONAL"].arn
}
resource "aws_cloudfront_function" "client" {
  name    = "fleetsec-client"
  runtime = "cloudfront-js-2.0"
  publish = true
  code    = <<-JS
 function handler(event) {
   event.request.headers['x-fleetsec-ip'] = {value: event.viewer.ip};
   return event.request;
 }
 JS
}
resource "aws_cloudfront_distribution" "api" {
  enabled    = true
  web_acl_id = aws_wafv2_web_acl.api["CLOUDFRONT"].arn
  aliases    = [var.viewer_domain]
  origin {
    custom_header {
      name  = "X-FleetSec-Origin"
      value = sensitive(terraform_data.origin.output)
    }
    domain_name = var.domain
    origin_id   = "api"
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }
  default_cache_behavior {
    target_origin_id           = "api"
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    response_headers_policy_id = "67f7725c-6f97-4210-82d7-5512b31e9d03"
    viewer_protocol_policy     = "https-only"
    # Managed CachingDisabled and AllViewerExceptHostHeader preserve Authorization.
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = "b689b0a8-53d0-40ab-baf2-68738e2966ac"
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.client.arn
    }
  }
  restrictions {
    geo_restriction {
      restriction_type = "whitelist"
      locations        = ["CO", "PE", "US"]
    }
  }
  viewer_certificate {
    acm_certificate_arn      = var.viewer_certificate
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }
  depends_on = [aws_lb_listener_rule.distribution, aws_wafv2_web_acl_association.regional]
}

output "target_group_arn" {
  value = aws_lb_target_group.api.arn
}
