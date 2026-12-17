output "sns_topic_arn" {
  description = "ARN du topic SNS pour les alarmes CloudWatch"
  value       = aws_sns_topic.alertes_infrastructure.arn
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
