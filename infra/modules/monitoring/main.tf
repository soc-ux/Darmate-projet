# ── Topic SNS pour les alertes d'infrastructure (Admin / equipe) ──────────────
moved {
  from = aws_sns_topic.alarms
  to   = aws_sns_topic.alertes_infrastructure
}

resource "aws_sns_topic" "alertes_infrastructure" {
  name = "${var.project_name}-alarms"
  tags = { Name = "${var.project_name}-alertes-infrastructure" }
}

moved {
  from = aws_sns_topic_subscription.admin_email
  to   = aws_sns_topic_subscription.email_administrateur
}

resource "aws_sns_topic_subscription" "email_administrateur" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.alertes_infrastructure.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# ── CloudWatch Log Groups (journaux applicatifs + systeme) ────────────────────
moved {
  from = aws_cloudwatch_log_group.backend
  to   = aws_cloudwatch_log_group.logs_applicatifs_backend
}

resource "aws_cloudwatch_log_group" "logs_applicatifs_backend" {
  name              = "/${var.project_name}/backend"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-applicatifs-backend" }
}

moved {
  from = aws_cloudwatch_log_group.frontend
  to   = aws_cloudwatch_log_group.logs_applicatifs_frontend
}

resource "aws_cloudwatch_log_group" "logs_applicatifs_frontend" {
  name              = "/${var.project_name}/frontend"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-applicatifs-frontend" }
}

moved {
  from = aws_cloudwatch_log_group.system
  to   = aws_cloudwatch_log_group.logs_systeme_ec2
}

resource "aws_cloudwatch_log_group" "logs_systeme_ec2" {
  name              = "/${var.project_name}/system"
  retention_in_days = 7
  tags              = { Name = "${var.project_name}-logs-systeme-ec2" }
}

# ── Alarmes CloudWatch -> SNS (rapides et declenchables en direct) ────────────
moved {
  from = aws_cloudwatch_metric_alarm.backend_high_cpu
  to   = aws_cloudwatch_metric_alarm.alarme_cpu_backend_eleve
}

resource "aws_cloudwatch_metric_alarm" "alarme_cpu_backend_eleve" {
  alarm_name          = "${var.project_name}-alarme-cpu-backend-eleve"
  alarm_description   = "CPU max des instances Backend superieur a 70% pendant 1 min (declenchable en direct)"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = 60
  statistic           = "Maximum"
  threshold           = 70
  treat_missing_data  = "notBreaching"

  dimensions = {
    AutoScalingGroupName = var.backend_asg_name
  }

  alarm_actions = [aws_sns_topic.alertes_infrastructure.arn]
  ok_actions    = [aws_sns_topic.alertes_infrastructure.arn]
}

moved {
  from = aws_cloudwatch_metric_alarm.alb_4xx_spike
  to   = aws_cloudwatch_metric_alarm.alarme_erreurs_4xx_alb
}

resource "aws_cloudwatch_metric_alarm" "alarme_erreurs_4xx_alb" {
  alarm_name          = "${var.project_name}-alarme-erreurs-4xx-alb"
  alarm_description   = "Pic d'erreurs HTTP 4xx sur le Load Balancer (>= 10 requetes en 1 min - declenchable en direct)"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "HTTPCode_Target_4XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Sum"
  threshold           = 10
  treat_missing_data  = "notBreaching"

  dimensions = {
    LoadBalancer = var.alb_arn_suffix
  }

  alarm_actions = [aws_sns_topic.alertes_infrastructure.arn]
  ok_actions    = [aws_sns_topic.alertes_infrastructure.arn]
}

moved {
  from = aws_cloudwatch_metric_alarm.alb_5xx
  to   = aws_cloudwatch_metric_alarm.alarme_erreurs_5xx_backend
}

resource "aws_cloudwatch_metric_alarm" "alarme_erreurs_5xx_backend" {
  alarm_name          = "${var.project_name}-alarme-erreurs-5xx-backend"
  alarm_description   = "Erreurs serveur HTTP 5xx sur l'API Backend (>= 3 erreurs en 1 min)"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "HTTPCode_Target_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 60
  statistic           = "Sum"
  threshold           = 3
  treat_missing_data  = "notBreaching"

  dimensions = {
    LoadBalancer = var.alb_arn_suffix
  }

  alarm_actions = [aws_sns_topic.alertes_infrastructure.arn]
  ok_actions    = [aws_sns_topic.alertes_infrastructure.arn]
}

moved {
  from = aws_cloudwatch_metric_alarm.rds_high_cpu
  to   = aws_cloudwatch_metric_alarm.alarme_cpu_base_rds_eleve
}

resource "aws_cloudwatch_metric_alarm" "alarme_cpu_base_rds_eleve" {
  alarm_name          = "${var.project_name}-alarme-cpu-base-rds-eleve"
  alarm_description   = "CPU de la base de donnees RDS MySQL superieur a 80%"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  treat_missing_data  = "notBreaching"

  dimensions = {
    DBInstanceIdentifier = var.rds_instance_id
  }

  alarm_actions = [aws_sns_topic.alertes_infrastructure.arn]
  ok_actions    = [aws_sns_topic.alertes_infrastructure.arn]
}

moved {
  from = aws_cloudwatch_metric_alarm.rds_low_storage
  to   = aws_cloudwatch_metric_alarm.alarme_stockage_base_rds_faible
}

resource "aws_cloudwatch_metric_alarm" "alarme_stockage_base_rds_faible" {
  alarm_name          = "${var.project_name}-alarme-stockage-base-rds-faible"
  alarm_description   = "Espace disque libre de la base RDS MySQL inferieur a 2 Go"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 1
  metric_name         = "FreeStorageSpace"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 2147483648
  treat_missing_data  = "notBreaching"

  dimensions = {
    DBInstanceIdentifier = var.rds_instance_id
  }

  alarm_actions = [aws_sns_topic.alertes_infrastructure.arn]
}
