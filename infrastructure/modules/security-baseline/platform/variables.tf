variable "vpc_id" {
  type = string
}
variable "api_id" {
  type = string
}
variable "alb_id" {
  type = string
}
variable "account" {
  type = string
}
variable "home" {
  type = string
}
variable "domain" {
  type = string
}
variable "certificate" {
  type = string
}
variable "regions" {
  type    = set(string)
  default = null
}
variable "alert_email" { type = string }
variable "rotation_lambda" { type = string }
variable "cloudfront_prefix_list" { type = string }
variable "viewer_certificate" { type = string }
variable "viewer_domain" { type = string }
