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

# --- Alarme 1 : un serveur n'est plus sain (declenchable : arreter nginx) ---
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
}