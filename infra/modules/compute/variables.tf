variable "project_name" {
  type        = string
  description = "Nom du projet, utilisé pour préfixer toutes les ressources"
}

variable "vpc_id" {
  type        = string
  description = "ID du VPC principal"
}

variable "public_subnet_ids" {
  type        = list(string)
  description = "Liste des IDs des sous-réseaux publics (AZ-A et AZ-B)"
}

variable "app_private_subnet_ids" {
  type        = list(string)
  description = "Liste des IDs des sous-réseaux privés applicatifs (AZ-A et AZ-B)"
}

variable "alb_security_group_id" {
  type        = string
  description = "ID du Security Group attaché à l'ALB"
}

variable "front_security_group_id" {
  type        = string
  description = "ID du Security Group des instances Frontend"
}

variable "app_security_group_id" {
  type        = string
  description = "ID du Security Group des instances Backend"
}

variable "aws_region" {
  type        = string
  description = "Region AWS"
  default     = "us-east-1"
}

variable "repo_url" {
  type        = string
  description = "URL du depot Git contenant l'application DarMate"
  default     = "https://github.com/soc-ux/Darmate-projet.git"
}

variable "db_address" {
  type        = string
  description = "Adresse DNS du serveur RDS MySQL (sans port)"
}

variable "db_name" {
  type        = string
  description = "Nom de la base de donnees MySQL"
  default     = "darmate"
}

variable "db_username" {
  type        = string
  description = "Utilisateur administrateur RDS"
  default     = "admin"
}

variable "db_password" {
  type        = string
  description = "Mot de passe RDS"
  sensitive   = true
}

variable "s3_bucket_name" {
  type        = string
  description = "Nom du bucket S3 pour les medias"
}

variable "ses_sender_email" {
  type        = string
  description = "Email expediteur SES (vide = ConsoleEmailSender)"
  default     = ""
}

variable "jwt_secret_key" {
  type        = string
  description = "Cle secrete JWT de l'API FastAPI"
  sensitive   = true
}

variable "backend_log_group_name" {
  type        = string
  description = "Nom du Log Group CloudWatch du backend"
  default     = "/darmate/backend"
}

variable "frontend_log_group_name" {
  type        = string
  description = "Nom du Log Group CloudWatch du frontend"
  default     = "/darmate/frontend"
}

variable "system_log_group_name" {
  type        = string
  description = "Nom du Log Group CloudWatch des journaux systeme"
  default     = "/darmate/system"
}

variable "admin_password" {
  type        = string
  description = "Mot de passe initial du compte admin DarMate"
  default     = ""
  sensitive   = true
}
