output "vpc_id" {
  value = module.reseau.vpc_id
}

output "bastion_public_ip" {
  value = module.reseau.bastion_public_ip
}

output "nat_asg_name" {
  value = module.reseau.nat_asg_name
}

output "private_route_table_id" {
  value = module.reseau.private_route_table_id
}

output "alb_dns_name" {
  value = module.reseau.alb_dns_name
}

output "asg_name" {
  value = module.reseau.asg_name
}

output "rds_endpoint" {
  value = module.donnees.db_endpoint
}

output "rds_multi_az" {
  value = module.donnees.db_multi_az
}

output "bucket_name" {
  value = module.stockage.bucket_name
}

output "cloudwatch_dashboard_name" {
  value = "padelbook"
}

output "sns_topic_arn" {
  value = module.supervision.sns_topic_arn
}
