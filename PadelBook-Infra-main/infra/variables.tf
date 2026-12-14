variable "admin_cidrs" {
  description = "Adresses IP /32 des membres autorisees en SSH. Jamais 0.0.0.0/0."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for c in var.admin_cidrs : endswith(c, "/32")])
    error_message = "Chaque adresse doit finir par /32, par exemple 41.226.10.5/32."
  }
}

variable "region" {
  description = "Region AWS imposee par le Learner Lab."
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Nom de l environnement de deploiement."
  type        = string
  default     = "dev"
}

variable "responsable" {
  description = "Responsable de l infrastructure (tag AWS)."
  type        = string
  default     = "Tarek"
}

variable "key_name" {
  description = "Paire de cles EC2 du Learner Lab."
  type        = string
  default     = "vockey"
}

variable "admin_email" {
  description = "Adresse e-mail de l administrateur cree par flask seed."
  type        = string
  default     = "admin@padelbook.tn"
}

variable "app_timezone" {
  description = "Fuseau horaire metier des clubs."
  type        = string
  default     = "Africa/Tunis"
}

variable "db_snapshot_identifier" {
  description = "Optionnel : identifiant d'un snapshot RDS manuel a restaurer lors de la creation."
  type        = string
  default     = ""
}

variable "db_multi_az" {
  description = "Activer Multi-AZ sur RDS (Standby automatique dans une 2e AZ)."
  type        = bool
  default     = true
}

variable "budget_alarm_usd" {
  description = "Seuil de l'alarme CloudWatch de budget estime en USD."
  type        = number
  default     = 25
}

variable "alert_email" {
  description = "Adresse e-mail abonnee aux alertes SNS (CloudWatch, ASG HA, pannes RDS)."
  type        = string
  default     = "contact.baraketchaima@gmail.com"
}
