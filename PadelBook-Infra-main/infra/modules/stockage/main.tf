variable "region" {
  description = "Region AWS pour le bucket S3."
  type        = string
  default     = "us-east-1"
}

data "aws_caller_identity" "me" {}

locals {
  bucket_name = "padelbook-app-${data.aws_caller_identity.me.account_id}"
  create_cmd = (
    var.region == "us-east-1"
    ? "aws s3api create-bucket --bucket ${local.bucket_name} --region ${var.region}"
    : "aws s3api create-bucket --bucket ${local.bucket_name} --region ${var.region} --create-bucket-configuration LocationConstraint=${var.region}"
  )
}

# On génère le fichier JSON de chiffrement en local pour éviter les bugs de guillemets Windows
resource "local_file" "encryption_json" {
  content = jsonencode({
    Rules = [
      {
        ApplyServerSideEncryptionByDefault = {
          SSEAlgorithm = "AES256"
        }
      }
    ]
  })
  filename = "${path.module}/encryption.json"
}

resource "null_resource" "create_bucket" {
  depends_on = [local_file.encryption_json]

  triggers = {
    bucket_name = local.bucket_name
    region      = var.region
  }

  provisioner "local-exec" {
    command = "aws s3api head-bucket --bucket ${self.triggers.bucket_name} --region ${self.triggers.region} || ${local.create_cmd}"
  }

  provisioner "local-exec" {
    command = "aws s3api put-public-access-block --bucket ${self.triggers.bucket_name} --region ${self.triggers.region} --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
  }

  # On utilise le fichier généré juste au-dessus
  provisioner "local-exec" {
    command = "aws s3api put-bucket-encryption --bucket ${self.triggers.bucket_name} --region ${self.triggers.region} --server-side-encryption-configuration file://${path.module}/encryption.json"
  }

  provisioner "local-exec" {
    command = "aws s3api put-bucket-versioning --bucket ${self.triggers.bucket_name} --region ${self.triggers.region} --versioning-configuration Status=Enabled"
  }
}