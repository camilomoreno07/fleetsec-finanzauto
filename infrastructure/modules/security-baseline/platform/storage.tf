locals {
  prefix = "fleetsec-${var.account}-${var.home}"
  root   = "arn:aws:iam::${var.account}:root"
  key_admin = {
    Sid       = "DelegateToAccountIAM"
    Effect    = "Allow"
    Principal = { AWS = local.root }
    Action    = ["kms:DescribeKey", "kms:GetKeyPolicy", "kms:PutKeyPolicy", "kms:ListResourceTags", "kms:TagResource", "kms:UntagResource", "kms:EnableKeyRotation", "kms:GetKeyRotationStatus", "kms:CreateGrant", "kms:Encrypt", "kms:Decrypt", "kms:ReEncryptFrom", "kms:ReEncryptTo", "kms:GenerateDataKey", "kms:GenerateDataKeyWithoutPlaintext"]
    Resource  = "*"
  }
  buckets = toset(["documents", "logs", "config", "flow"])
}
resource "aws_kms_key" "service" {
  for_each                = toset(["rds", "s3", "ecs"])
  description             = "FleetSec ${each.key}"
  enable_key_rotation     = true
  rotation_period_in_days = 365
  deletion_window_in_days = 30
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.key_admin,
      { Sid       = "ScopedDelivery", Effect = "Allow",
        Principal = { Service = each.key == "s3" ? ["cloudtrail.amazonaws.com", "delivery.logs.amazonaws.com", "config.amazonaws.com"] : ["secretsmanager.amazonaws.com"] },
        Action    = ["kms:GenerateDataKey", "kms:DescribeKey", "kms:Decrypt"], Resource = "*",
      Condition = { StringEquals = { "aws:SourceAccount" = var.account } } }
    ]
  })
}
resource "aws_s3_account_public_access_block" "account" {
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket" "store" {
  for_each            = local.buckets
  bucket              = "${local.prefix}-${each.key}"
  object_lock_enabled = each.key == "logs"
}
resource "aws_s3_bucket_versioning" "store" {
  for_each = local.buckets
  bucket   = aws_s3_bucket.store[each.key].id
  versioning_configuration {
    status = "Enabled"
  }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "store" {
  for_each = local.buckets
  bucket   = aws_s3_bucket.store[each.key].id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.service["s3"].arn
    }
  }
}
resource "aws_s3_bucket_lifecycle_configuration" "archive" {
  for_each = local.buckets
  bucket   = aws_s3_bucket.store[each.key].id
  rule {
    id     = "archive"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
    transition {
      days          = 180
      storage_class = "GLACIER"
    }
  }
}
resource "aws_s3_bucket_object_lock_configuration" "logs" {
  bucket     = aws_s3_bucket.store["logs"].id
  depends_on = [aws_s3_bucket_versioning.store]
  rule {
    default_retention {
      mode = "COMPLIANCE"
      days = 365
    }
  }
}
resource "aws_db_subnet_group" "data" {
  subnet_ids = [for z in local.zones : aws_subnet.layer["data-${z}"].id]
}
resource "aws_db_parameter_group" "postgres" {
  family = "postgres16"
  parameter {
    name         = "rds.force_ssl"
    value        = "1"
    apply_method = "pending-reboot"
  }
  parameter {
    name  = "log_connections"
    value = "1"
  }
}
resource "aws_db_instance" "db" {
  identifier                      = "fleetsec"
  engine                          = "postgres"
  engine_version                  = "16"
  auto_minor_version_upgrade      = true
  instance_class                  = "db.t4g.medium"
  allocated_storage               = 30
  storage_type                    = "gp3"
  username                        = "fleetowner"
  manage_master_user_password     = true
  master_user_secret_kms_key_id   = aws_kms_key.service["rds"].arn
  db_subnet_group_name            = aws_db_subnet_group.data.name
  parameter_group_name            = aws_db_parameter_group.postgres.name
  vpc_security_group_ids          = [aws_security_group.database.id]
  multi_az                        = true
  publicly_accessible             = false
  storage_encrypted               = true
  kms_key_id                      = aws_kms_key.service["rds"].arn
  backup_retention_period         = 7
  deletion_protection             = true
  copy_tags_to_snapshot           = true
  final_snapshot_identifier       = "fleetsec-final"
  enabled_cloudwatch_logs_exports = ["postgresql"]
}
resource "aws_secretsmanager_secret_rotation" "owner" {
  secret_id          = aws_db_instance.db.master_user_secret[0].secret_arn
  rotate_immediately = false
  rotation_rules {
    automatically_after_days = 30
  }
}

resource "aws_s3_bucket_public_access_block" "private" {
  for_each                = local.buckets
  bucket                  = aws_s3_bucket.store[each.key].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
