output "sns_topic_arn" {
  description = "ARN du topic SNS pour les alarmes CloudWatch"
  value       = aws_sns_topic.alarms.arn
}

output "backend_log_group_name" {
  description = "Nom du Log Group CloudWatch du backend"
  value       = aws_cloudwatch_log_group.backend.name
}

output "frontend_log_group_name" {
  description = "Nom du Log Group CloudWatch du frontend"
  value       = aws_cloudwatch_log_group.frontend.name
}
