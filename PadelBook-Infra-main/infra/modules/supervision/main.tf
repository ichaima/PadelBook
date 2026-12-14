data "aws_caller_identity" "current" {}

# --- Notifications SNS par e-mail (CloudWatch, ASG HA, evenements RDS) ---
resource "aws_sns_topic" "alertes" {
  name = "padelbook-alertes"
}

resource "aws_sns_topic_policy" "alertes" {
  arn = aws_sns_topic.alertes.arn
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowAccountAndAwsServicesPublish"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action    = "sns:Publish"
        Resource  = aws_sns_topic.alertes.arn
      },
      {
        Sid       = "AllowCloudWatchRdsEventsPublish"
        Effect    = "Allow"
        Principal = { Service = ["cloudwatch.amazonaws.com", "rds.amazonaws.com", "events.amazonaws.com"] }
        Action    = "sns:Publish"
        Resource  = aws_sns_topic.alertes.arn
      }
    ]
  })
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.alertes.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Notification e-mail automatique lors de toute terminaison / lancement EC2 dans l ASG
resource "aws_autoscaling_notification" "app_ha" {
  group_names = [var.asg_name]
  notifications = [
    "autoscaling:EC2_INSTANCE_LAUNCH",
    "autoscaling:EC2_INSTANCE_TERMINATE",
    "autoscaling:EC2_INSTANCE_LAUNCH_ERROR",
    "autoscaling:EC2_INSTANCE_TERMINATE_ERROR",
  ]
  topic_arn = aws_sns_topic.alertes.arn
}

# Notification e-mail automatique lors d une panne, bascule Multi-AZ ou restauration RDS
resource "aws_db_event_subscription" "rds_events" {
  name        = "padelbook-rds-events"
  sns_topic   = aws_sns_topic.alertes.arn
  source_type = "db-instance"
  source_ids  = [var.db_identifier]
  event_categories = [
    "availability",
    "failover",
    "failure",
    "recovery",
    "restoration",
    "deletion",
  ]
}

# --- Tableau de bord : requetes, temps de reponse, erreurs, CPU, base ---
resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "padelbook"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title   = "Requetes ALB (par minute)", region = var.region, stat = "Sum", period = 60
          metrics = [["AWS/ApplicationELB", "RequestCount", "LoadBalancer", var.alb_arn_suffix]]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title   = "Temps de reponse (secondes)", region = var.region, stat = "Average", period = 60
          metrics = [["AWS/ApplicationELB", "TargetResponseTime", "LoadBalancer", var.alb_arn_suffix]]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 12, height = 6
        properties = {
          title = "Erreurs 5xx", region = var.region, stat = "Sum", period = 60
          metrics = [
            ["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", "LoadBalancer", var.alb_arn_suffix],
            ["AWS/ApplicationELB", "HTTPCode_ELB_5XX_Count", "LoadBalancer", var.alb_arn_suffix]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 6, width = 12, height = 6
        properties = {
          title = "Serveurs sains / non sains", region = var.region, stat = "Maximum", period = 60
          metrics = [
            ["AWS/ApplicationELB", "HealthyHostCount", "LoadBalancer", var.alb_arn_suffix, "TargetGroup", var.tg_arn_suffix],
            ["AWS/ApplicationELB", "UnHealthyHostCount", "LoadBalancer", var.alb_arn_suffix, "TargetGroup", var.tg_arn_suffix]
          ]
        }
      },
      {
        type = "metric", x = 0, y = 12, width = 12, height = 6
        properties = {
          title = "CPU des serveurs App & NAT (%)", region = var.region, stat = "Average", period = 60
          metrics = [
            ["AWS/EC2", "CPUUtilization", "AutoScalingGroupName", var.asg_name],
            ["AWS/EC2", "CPUUtilization", "AutoScalingGroupName", var.nat_asg_name]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 12, width = 12, height = 6
        properties = {
          title   = "Base : connexions", region = var.region, stat = "Average", period = 60
          metrics = [["AWS/RDS", "DatabaseConnections", "DBInstanceIdentifier", var.db_identifier]]
        }
      }
    ]
  })
}

# --- Alarme 1 : un serveur n'est plus sain (declenchable : arreter nginx ou EC2) ---
resource "aws_cloudwatch_metric_alarm" "cibles_non_saines" {
  alarm_name          = "padelbook-cibles-non-saines"
  alarm_description   = "Au moins un serveur est declare non sain par l'ALB."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  dimensions          = { LoadBalancer = var.alb_arn_suffix, TargetGroup = var.tg_arn_suffix }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
  ok_actions          = [aws_sns_topic.alertes.arn]
}

# --- Alarme 2 : CPU eleve (declenchable : charger le CPU d'un serveur) ---
resource "aws_cloudwatch_metric_alarm" "cpu_eleve" {
  alarm_name          = "padelbook-cpu-eleve"
  alarm_description   = "CPU moyen des serveurs au-dessus de 70 %."
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  dimensions          = { AutoScalingGroupName = var.asg_name }
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 2
  threshold           = 70
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
  ok_actions          = [aws_sns_topic.alertes.arn]
}

# --- Alarme 3 : espace disque de la base faible (moins de 2 Go) ---
resource "aws_cloudwatch_metric_alarm" "base_espace" {
  alarm_name          = "padelbook-base-espace-faible"
  alarm_description   = "Moins de 2 Go d'espace libre sur la base."
  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  dimensions          = { DBInstanceIdentifier = var.db_identifier }
  statistic           = "Minimum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 2000000000
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
  ok_actions          = [aws_sns_topic.alertes.arn]
}

# --- Alarme 4 : CPU eleve sur l Auto Scaling Group NAT ---
resource "aws_cloudwatch_metric_alarm" "nat_cpu_eleve" {
  alarm_name          = "padelbook-nat-cpu-eleve"
  alarm_description   = "CPU moyen de l ASG NAT au-dessus de 70 %."
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  dimensions          = { AutoScalingGroupName = var.nat_asg_name }
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 2
  threshold           = 70
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
  ok_actions          = [aws_sns_topic.alertes.arn]
}

# --- Alarme 5 : Alarme de budget / cout estime AWS (CloudWatch Billing en us-east-1) ---
resource "aws_cloudwatch_metric_alarm" "budget_estime" {
  alarm_name          = "padelbook-budget-estime"
  alarm_description   = "Depassement du seuil de cout estime (${var.budget_alarm_usd} USD)."
  namespace           = "AWS/Billing"
  metric_name         = "EstimatedCharges"
  dimensions          = { Currency = "USD" }
  statistic           = "Maximum"
  period              = 21600
  evaluation_periods  = 1
  threshold           = var.budget_alarm_usd
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
}

# --- Alarme 6 : Erreurs API 5xx (declenchee en ~60s si la base RDS est injoignable) ---
resource "aws_cloudwatch_metric_alarm" "erreurs_5xx" {
  alarm_name          = "padelbook-erreurs-5xx"
  alarm_description   = "Erreurs HTTP 5xx detectees sur les cibles API (ex. panne connexion RDS)."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = var.alb_arn_suffix }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alertes.arn]
  ok_actions          = [aws_sns_topic.alertes.arn]
}
