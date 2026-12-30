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
variable "rotation_lambda" { type = string }
