terraform {
  required_version = ">= 1.11.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 4.0" # Learner Lab : voir docs
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
    local = {
      source  = "hashicorp/local"
      version = ">= 2.5"
    }
    null = {
      source  = "hashicorp/null"
      version = ">= 3.2"
    }
  }

  backend "s3" {}
}

locals {
  tags = {
    Projet        = "padelbook"
    Groupe        = "ING-4-CIM"
    Environnement = var.environment
    Responsable   = var.responsable
    "GéréPar"     = "Terraform"
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = local.tags
  }
}

resource "random_password" "secret_key" {
  length  = 48
  special = false
}

resource "random_password" "jwt_secret_key" {
  length  = 64
  special = false
}

resource "random_password" "seed_admin_password" {
  length  = 20
  special = false
}

module "reseau" {
  source         = "./modules/reseau"
  region         = var.region
  admin_cidrs    = var.admin_cidrs
  key_name       = var.key_name
  tags           = local.tags
  secrets_bucket = module.stockage.bucket_name
}

module "donnees" {
  source                 = "./modules/donnees"
  subnet_ids             = module.reseau.private_data_subnet_ids
  sg_db_id               = module.reseau.sg_db_id
  db_snapshot_identifier = var.db_snapshot_identifier
  db_multi_az            = var.db_multi_az
}

module "stockage" {
  source = "./modules/stockage"
  region = var.region
}

resource "aws_s3_object" "db_secret" {
  bucket                 = module.stockage.bucket_name
  key                    = "secrets/db.env"
  server_side_encryption = "AES256"
  content                = <<-EOT
    FLASK_ENV=production
    FLASK_APP=run.py
    DB_HOST=${module.donnees.db_endpoint}
    DB_PORT=${module.donnees.db_port}
    DB_NAME=${module.donnees.db_name}
    DB_USER=padelbook_admin
    DB_PASSWORD=${module.donnees.db_password}
    SECRET_KEY=${random_password.secret_key.result}
    JWT_SECRET_KEY=${random_password.jwt_secret_key.result}
    APP_TIMEZONE=${var.app_timezone}
    SEED_ADMIN_EMAIL=${var.admin_email}
    SEED_ADMIN_PASSWORD=${random_password.seed_admin_password.result}
    PAYMENT_PROVIDER=none
    PAYMENT_PROVIDER_SECRET=
  EOT

  depends_on = [module.stockage]
}

module "supervision" {
  source           = "./modules/supervision"
  region           = var.region
  alb_arn_suffix   = module.reseau.alb_arn_suffix
  tg_arn_suffix    = module.reseau.tg_arn_suffix
  asg_name         = module.reseau.asg_name
  nat_asg_name     = module.reseau.nat_asg_name
  db_identifier    = module.donnees.db_identifier
  budget_alarm_usd = var.budget_alarm_usd
  alert_email      = var.alert_email
}