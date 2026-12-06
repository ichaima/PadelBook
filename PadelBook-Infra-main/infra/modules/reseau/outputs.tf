output "vpc_id" { value = aws_vpc.main.id }
output "private_app_subnet_a_id" { value = aws_subnet.private_app_a.id }
output "sg_app_id" { value = aws_security_group.app.id }
output "sg_db_id" { value = aws_security_group.db.id }
output "bastion_public_ip" { value = aws_instance.bastion.public_ip }
output "nat_asg_name" { value = aws_autoscaling_group.nat.name }
output "private_route_table_id" { value = aws_route_table.private.id }
output "alb_dns_name" { value = aws_lb.app.dns_name }
output "target_group_arn" { value = aws_lb_target_group.app.arn }
output "private_data_subnet_ids" {
  value = [aws_subnet.private_data_a.id, aws_subnet.private_data_b.id]
}
output "asg_name" { value = aws_autoscaling_group.app.name }
output "alb_arn_suffix" { value = aws_lb.app.arn_suffix }
output "tg_arn_suffix" { value = aws_lb_target_group.app.arn_suffix }
