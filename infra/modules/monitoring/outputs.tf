output "sns_topic_arn" {
  description = "ARN du topic SNS pour les alarmes CloudWatch"
  value       = aws_sns_topic.alertes_infrastructure.arn
}

output "backend_log_group_name" {
  description = "Nom du Log Group CloudWatch du backend"
  value       = aws_cloudwatch_log_group.logs_applicatifs_backend.name
}

output "frontend_log_group_name" {
  description = "Nom du Log Group CloudWatch du frontend"
  value       = aws_cloudwatch_log_group.logs_applicatifs_frontend.name
}

output "system_log_group_name" {
  description = "Nom du Log Group CloudWatch des journaux systeme"
  value       = aws_cloudwatch_log_group.logs_systeme_ec2.name
}

output "alarm_names" {
  description = "Noms des alarmes CloudWatch configurees"
  value = [
    aws_cloudwatch_metric_alarm.alarme_cpu_backend_eleve.alarm_name,
    aws_cloudwatch_metric_alarm.alarme_erreurs_4xx_alb.alarm_name,
    aws_cloudwatch_metric_alarm.alarme_erreurs_5xx_backend.alarm_name,
    aws_cloudwatch_metric_alarm.alarme_cpu_base_rds_eleve.alarm_name,
    aws_cloudwatch_metric_alarm.alarme_stockage_base_rds_faible.alarm_name,
  ]
}
