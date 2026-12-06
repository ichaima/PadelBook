variable "subnet_ids" {
  description = "Les 2 sous-reseaux prives de donnees."
  type        = list(string)
}

variable "sg_db_id" {
  description = "Groupe de securite de la base (3306 depuis sg-app seulement)."
  type        = string
}

variable "db_snapshot_identifier" {
  description = "Optionnel : identifiant d un snapshot RDS manuel a restaurer."
  type        = string
  default     = ""
}

variable "db_multi_az" {
  description = "Activer Multi-AZ (instance Standby dans une 2e zone de disponibilite)."
  type        = bool
  default     = true
}