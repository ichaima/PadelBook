output "db_endpoint" { value = aws_db_instance.main.address }
output "db_port" { value = aws_db_instance.main.port }
output "db_name" { value = aws_db_instance.main.db_name }
output "db_identifier" { value = aws_db_instance.main.identifier }
output "db_multi_az" { value = aws_db_instance.main.multi_az }
output "db_password" {
  value     = random_password.db.result
  sensitive = true
}