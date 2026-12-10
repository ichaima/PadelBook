# 1. Le Load Balancer (Le chef d'orchestre)
resource "aws_lb" "app" {
  name               = "padelbook-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = [aws_subnet.public_a.id, aws_subnet.public_b.id]

  tags = { Name = "padelbook-alb" }
}

# 2. Le groupe cible (où l'ALB envoie le trafic)
resource "aws_lb_target_group" "app" {
  name                 = "padelbook-tg"
  port                 = 80
  protocol             = "HTTP"
  vpc_id               = aws_vpc.main.id
  deregistration_delay = 30

  health_check {
    path                = "/health"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

# 3. Le listener (écoute sur le port 80 et redirige vers le groupe cible)
resource "aws_lb_listener" "front_end" {
  load_balancer_arn = aws_lb.app.arn
  port              = "80"
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

# 4. Le Launch Template (le modele des serveurs)
resource "aws_launch_template" "app" {
  name_prefix            = "padelbook-lt-"
  image_id               = data.aws_ami.amazon_linux_2023.id
  instance_type          = "t3.micro"
  key_name               = var.key_name
  vpc_security_group_ids = [aws_security_group.app.id]

  iam_instance_profile {
    name = "LabInstanceProfile"
  }

  credit_specification {
    cpu_credits = "unlimited"
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  monitoring {
    enabled = true
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_type           = "gp3"
      volume_size           = 8
      encrypted             = true
      delete_on_termination = true
    }
  }

  user_data = base64encode(templatefile("${path.module}/templates/user_data.sh.tftpl", {
    region         = var.region
    secrets_bucket = var.secrets_bucket
    secrets_key    = var.secrets_key
  }))

  tag_specifications {
    resource_type = "instance"
    tags          = merge(var.tags, { Name = "padelbook-app-asg" })
  }

  tag_specifications {
    resource_type = "volume"
    tags          = var.tags
  }

  update_default_version = true

  lifecycle {
    create_before_destroy = true
  }
}

# 5. L'Auto Scaling Group
resource "aws_autoscaling_group" "app" {
  name             = "padelbook-asg"
  min_size         = 2
  max_size         = 3
  desired_capacity = 2

  vpc_zone_identifier = [aws_subnet.private_app_a.id, aws_subnet.private_app_b.id]
  target_group_arns   = [aws_lb_target_group.app.arn]

  health_check_type         = "ELB"
  health_check_grace_period = 420
  wait_for_capacity_timeout = "10m"

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  tag {
    key                 = "Name"
    value               = "padelbook-app-asg"
    propagate_at_launch = true
  }

  depends_on = [
    aws_autoscaling_group.nat,
    aws_cloudwatch_log_group.nginx,
    aws_cloudwatch_log_group.api,
    aws_cloudwatch_log_group.system,
  ]
}

# 6. La politique de scaling CPU
resource "aws_autoscaling_policy" "cpu" {
  name                   = "padelbook-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 60
  }
}

# Groupes de journaux CloudWatch pour nginx, API et systeme (crees AVANT les serveurs)
resource "aws_cloudwatch_log_group" "nginx" {
  name              = "/padelbook/nginx"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/padelbook/api"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "system" {
  name              = "/padelbook/system"
  retention_in_days = 7
}
