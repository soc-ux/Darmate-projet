variable "project_name" {
  type        = string
  description = "Nom du projet"
}

variable "alert_email" {
  type        = string
  description = "Email de l'administrateur abonne au topic SNS (laisser vide pour ne pas creer d'abonnement)"
  default     = ""
}

variable "backend_asg_name" {
  type        = string
  description = "Nom de l'Auto Scaling Group Backend"
}

variable "alb_arn_suffix" {
  type        = string
  description = "Suffixe ARN de l'ALB (ex: app/darmate-alb/...)"
}

variable "rds_instance_id" {
  type        = string
  description = "Identifiant de l'instance RDS MySQL"
}
