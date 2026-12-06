variable "region" {
  description = "Region AWS pour les appels S3 et agents."
  type        = string
  default     = "us-east-1"
}
variable "admin_cidrs" {
  description = "Adresses IP /32 autorisees en SSH vers la NAT instance."
  type        = list(string)
  default     = []
}
variable "key_name" {
  description = "Paire de cles du Learner Lab."
  type        = string
  default     = "vockey"
}
variable "tags" {
  description = "Etiquettes a mettre sur les serveurs lances par l'Auto Scaling Group."
  type        = map(string)
  default     = {}
}
variable "secrets_bucket" {
  description = "Bucket S3 qui contient le fichier secret de la base."
  type        = string
}

variable "secrets_key" {
  description = "Chemin du fichier secret dans le bucket."
  type        = string
  default     = "secrets/db.env"
}
variable "nat_min_size" {
  description = "Nombre minimal d instances NAT dans l Auto Scaling Group NAT."
  type        = number
  default     = 1
}
variable "nat_max_size" {
  description = "Nombre maximal d instances NAT dans l Auto Scaling Group NAT."
  type        = number
  default     = 2
}