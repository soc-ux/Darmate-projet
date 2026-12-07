output "alb_dns_name" {
  description = "URL publique de l'ALB — collez cette URL dans votre navigateur pour tester"
  value       = aws_lb.main.dns_name
}

output "alb_arn" {
  description = "ARN de l'ALB (utilisé par d'autres modules si besoin)"
  value       = aws_lb.main.arn
}

output "alb_arn_suffix" {
  description = "Suffixe ARN de l'ALB pour les alarmes CloudWatch"
  value       = aws_lb.main.arn_suffix
}

output "frontend_tg_arn" {
  description = "ARN du Target Group Frontend"
  value       = aws_lb_target_group.frontend.arn
}

output "backend_tg_arn" {
  description = "ARN du Target Group Backend"
  value       = aws_lb_target_group.backend.arn
}

output "frontend_asg_name" {
  description = "Nom de l'ASG Frontend"
  value       = aws_autoscaling_group.frontend.name
}

output "backend_asg_name" {
  description = "Nom de l'ASG Backend"
  value       = aws_autoscaling_group.backend.name
}
