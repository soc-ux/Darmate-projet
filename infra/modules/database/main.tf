
resource "aws_db_subnet_group" "main" {
  name        = "${var.project_name}-db-subnet-group"
  description = "Subnet group pour RDS MySQL Multi-AZ "
  subnet_ids  = var.db_subnet_ids

  tags = { Name = "${var.project_name}-db-subnet-group" }
}


resource "random_string" "snap_suffix" {
  length  = 6
  special = false
  upper   = false
}

locals {
  from_snapshot     = try(trimspace(var.db_snapshot_identifier), "") != ""
  custom_final_snap = try(trimspace(var.db_final_snapshot_identifier), "")
  final_snap_id     = local.custom_final_snap != "" ? local.custom_final_snap : "${var.project_name}-mysql-final-${random_string.snap_suffix.result}"
}


resource "aws_db_instance" "mysql" {
  identifier          = "${var.project_name}-mysql"
  snapshot_identifier = local.from_snapshot ? trimspace(var.db_snapshot_identifier) : null


  engine         = "mysql"
  engine_version = "8.0"

  instance_class    = var.db_instance_class
  allocated_storage = var.db_allocated_storage
  storage_type      = "gp3"

  # MySQL RDS interdit db_name lors d'une restauration depuis un snapshot
  db_name  = local.from_snapshot ? null : var.db_name
  username = local.from_snapshot ? null : var.db_username
  password = local.from_snapshot ? null : var.db_password

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [var.db_security_group_id]
  publicly_accessible    = false


  multi_az = true

  backup_retention_period = 7                     
  backup_window           = "02:00-03:00"         
  maintenance_window      = "Mon:03:00-Mon:04:00" 

  storage_encrypted = true

  deletion_protection = false

  skip_final_snapshot       = false
  final_snapshot_identifier = local.final_snap_id

  lifecycle {
    ignore_changes = [snapshot_identifier, db_name, username, password]
  }

  tags = { Name = "${var.project_name}-mysql-primary" }
}
