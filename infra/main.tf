data "aws_availability_zones" "available" {
  state = "available"
}

resource "random_password" "jwt_secret" {
  length  = 64
  special = false
}

locals {
  effective_jwt_secret = var.jwt_secret_key != "" ? var.jwt_secret_key : random_password.jwt_secret.result
}

# CloudWatch Log Groups crees avant le module compute pour que terraform destroy
# termine les instances EC2 avant de supprimer les Log Groups (evite leur recreation auto par l'agent).
resource "aws_cloudwatch_log_group" "logs_applicatifs_backend" {
  name              = "/${var.project_name}/backend"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-applicatifs-backend" }
}

resource "aws_cloudwatch_log_group" "logs_applicatifs_frontend" {
  name              = "/${var.project_name}/frontend"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-applicatifs-frontend" }
}

resource "aws_cloudwatch_log_group" "logs_systeme_ec2" {
  name              = "/${var.project_name}/system"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-systeme-ec2" }
}

# 1. Module Reseau (VPC, 6 subnets multi-AZ, IGW, NAT Gateway, VPC Endpoint S3)
module "network" {
  source       = "./modules/network"
  project_name = var.project_name
  vpc_cidr     = var.vpc_cidr
  azs          = slice(data.aws_availability_zones.available.names, 0, 2)
}

# 2. Module Securite (sg-alb -> sg-front -> sg-app -> sg-db)
module "security" {
  source       = "./modules/security"
  project_name = var.project_name
  vpc_id       = module.network.vpc_id
}

# 3. Module Stockage (Bucket S3 privé pour les photos des annonces)
module "storage" {
  source       = "./modules/storage"
  project_name = var.project_name
  aws_region   = var.aws_region
}

# 4. Module Base de Données (RDS MySQL Multi-AZ dans les sous-réseaux DB privés)
module "database" {
  source                       = "./modules/database"
  project_name                 = var.project_name
  db_subnet_ids                = module.network.db_private_subnet_ids
  db_security_group_id         = module.security.db_sg_id # sg-db : seul le Backend peut se connecter
  db_password                  = var.db_password          # Passé via variable sensible (terraform.tfvars)
  db_snapshot_identifier       = var.db_snapshot_identifier
  db_final_snapshot_identifier = var.db_final_snapshot_identifier
  restore_from_latest_snapshot = var.restore_from_latest_snapshot
  depends_on                   = [module.network, module.security]
}

# 5. Module Calcul (ALB + ASG Frontend dans subnets publics + ASG Backend dans subnets privés)
module "compute" {
  source                  = "./modules/compute"
  project_name            = var.project_name
  vpc_id                  = module.network.vpc_id
  public_subnet_ids       = module.network.public_subnet_ids      # AZ-A et AZ-B publics (ALB + ASG Frontend)
  app_private_subnet_ids  = module.network.app_private_subnet_ids # AZ-A et AZ-B privés (ASG Backend)
  alb_security_group_id   = module.security.alb_sg_id
  front_security_group_id = module.security.front_sg_id # sg-front → ASG Frontend
  app_security_group_id   = module.security.app_sg_id   # sg-app   → ASG Backend
  aws_region              = var.aws_region
  repo_url                = var.repo_url
  db_address              = module.database.db_address
  db_name                 = module.database.db_name
  db_username             = module.database.db_username
  db_password             = var.db_password
  s3_bucket_name          = module.storage.bucket_name
  jwt_secret_key          = local.effective_jwt_secret
  admin_password          = var.admin_password
  backend_log_group_name  = aws_cloudwatch_log_group.logs_applicatifs_backend.name
  frontend_log_group_name = aws_cloudwatch_log_group.logs_applicatifs_frontend.name
  system_log_group_name   = aws_cloudwatch_log_group.logs_systeme_ec2.name
  depends_on              = [module.network, module.database, module.storage]
}

# 6. Module Monitoring (CloudWatch Logs/Alarms + SNS -> Admin)
module "monitoring" {
  source           = "./modules/monitoring"
  project_name     = var.project_name
  alert_email      = var.alert_email
  backend_asg_name = module.compute.backend_asg_name
  alb_arn_suffix   = module.compute.alb_arn_suffix
  rds_instance_id  = module.database.db_instance_id
  depends_on       = [module.compute, module.database]
}
