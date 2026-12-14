variable "region" {
  type = string
}
variable "alb_arn_suffix" {
  type = string
}
variable "tg_arn_suffix" {
  type = string
}
variable "asg_name" {
  type = string
}
variable "nat_asg_name" {
  type = string
}
variable "db_identifier" {
  type = string
}
variable "budget_alarm_usd" {
  description = "Seuil de l'alarme CloudWatch de cout estime (USD)."
  type        = number
  default     = 25
}

variable "alert_email" {
  description = "Adresse e-mail pour les notifications SNS (laisser vide pour desactiver)."
  type        = string
  default     = ""
}