# Mot de passe genere par Terraform : jamais ecrit dans Git ni dans le code
resource "random_password" "db" {
  length  = 24
  special = false
}

# Dit a RDS dans quels sous-reseaux il a le droit de vivre
resource "aws_db_subnet_group" "main" {
  name       = "padelbook-db-subnets"
  subnet_ids = var.subnet_ids
  tags       = { Name = "padelbook-db-subnets" }
}

resource "aws_db_instance" "main" {
  identifier          = "padelbook-db"
  engine              = "mysql"
  engine_version      = "8.0"
  instance_class      = "db.t3.micro"
  snapshot_identifier = var.db_snapshot_identifier != "" ? var.db_snapshot_identifier : null

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = var.db_snapshot_identifier == "" ? "padelbook" : null
  username = var.db_snapshot_identifier == "" ? "padelbook_admin" : null
  password = var.db_snapshot_identifier == "" ? random_password.db.result : null

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [var.sg_db_id]
  publicly_accessible    = false
  multi_az               = var.db_multi_az

  # Sauvegarde automatique chaque nuit, gardee 1 jour (RPO 24 h)
  backup_retention_period = 1
  backup_window           = "02:00-03:00"

  # Le snapshot avant destruction est pris par scripts/destroy.sh
  skip_final_snapshot = true
  deletion_protection = false
  apply_immediately   = true

  tags = { Name = "padelbook-db" }
}