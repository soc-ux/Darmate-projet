variable "aws_region" {
  description = "Region AWS imposee pour le projet"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Prefixe du projet"
  type        = string
  default     = "darmate"
}

variable "vpc_cidr" {
  description = "Plage CIDR du VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "db_password" {
  description = "Mot de passe administrateur RDS MySQL (ne jamais le coder en dur)"
  type        = string
  sensitive   = true # Terraform masque cette valeur dans tous les outputs et logs
}

variable "jwt_secret_key" {
  description = "Cle secrete JWT pour l'API FastAPI (laisser vide pour generation automatique)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "alert_email" {
  description = "Email de l'administrateur pour recevoir les alarmes CloudWatch via SNS (optionnel)"
  type        = string
  default     = ""
}

variable "repo_url" {
  description = "URL du depot Git de l'application DarMate"
  type        = string
  default     = "https://github.com/soc-ux/Darmate-projet.git"
}

variable "admin_password" {
  description = "Mot de passe initial du compte admin@darmate.tn (a definir dans terraform.tfvars)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "db_snapshot_identifier" {
  description = "ID d'un snapshot RDS existant pour restaurer les comptes et publications au nouvel apply"
  type        = string
  default     = null
}

variable "db_final_snapshot_identifier" {
  description = "Nom du snapshot RDS cree automatiquement lors du terraform destroy"
  type        = string
  default     = ""
}

variable "restore_from_latest_snapshot" {
  description = "Restaurer automatiquement le dernier snapshot RDS manuel lors du terraform apply"
  type        = bool
  default     = true
}
