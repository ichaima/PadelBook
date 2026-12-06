data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}

# Launch Template pour l'Auto Scaling Group NAT (auto-reparation + routage dynamique)
resource "aws_launch_template" "nat" {
  name_prefix   = "padelbook-nat-lt-"
  image_id      = data.aws_ami.amazon_linux_2023.id
  instance_type = "t3.micro"
  key_name      = var.key_name

  iam_instance_profile {
    name = "LabInstanceProfile"
  }

  credit_specification {
    cpu_credits = "standard"
  }

  monitoring {
    enabled = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  network_interfaces {
    associate_public_ip_address = true
    security_groups             = [aws_security_group.nat.id]
    delete_on_termination       = true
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

  user_data = base64encode(<<-EOF
    #!/bin/bash
    set -euxo pipefail

    TOKEN=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
    IID=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id)
    AZ=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/placement/availability-zone)

    echo 'net.ipv4.ip_forward = 1' > /etc/sysctl.d/99-nat.conf
    sysctl -p /etc/sysctl.d/99-nat.conf

    for i in $(seq 1 20); do dnf install -y iptables-services && break || sleep 10; done

    INTERFACE=$(ip route show default | awk '{print $5; exit}')
    iptables -t nat -C POSTROUTING -o "$INTERFACE" -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -o "$INTERFACE" -j MASQUERADE
    iptables -F FORWARD
    iptables -A FORWARD -j ACCEPT

    service iptables save
    systemctl enable --now iptables

    # Desactiver Source/Destination check + pointer la route privee 0.0.0.0/0 sur cette instance NAT
    for i in $(seq 1 15); do
      aws ec2 modify-instance-attribute --instance-id "$IID" --no-source-dest-check --region "${var.region}" && break || sleep 5
    done
    for i in $(seq 1 15); do
      (aws ec2 replace-route --route-table-id "${aws_route_table.private.id}" --destination-cidr-block 0.0.0.0/0 --instance-id "$IID" --region "${var.region}" 2>/dev/null \
        || aws ec2 create-route --route-table-id "${aws_route_table.private.id}" --destination-cidr-block 0.0.0.0/0 --instance-id "$IID" --region "${var.region}") \
        && break || sleep 5
    done

    echo "PADELBOOK-NAT-OK $IID $AZ $(date -u +%FT%TZ)" | tee /dev/console
  EOF
  )

  tag_specifications {
    resource_type = "instance"
    tags          = merge(var.tags, { Name = "padelbook-nat-asg" })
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

# Auto Scaling Group NAT multi-AZ (remplacement automatique si l'instance NAT tombe)
resource "aws_autoscaling_group" "nat" {
  name             = "padelbook-nat-asg"
  min_size         = var.nat_min_size
  max_size         = var.nat_max_size
  desired_capacity = var.nat_min_size

  vpc_zone_identifier       = [aws_subnet.public_a.id, aws_subnet.public_b.id]
  health_check_type         = "EC2"
  health_check_grace_period = 120
  wait_for_capacity_timeout = "5m"

  launch_template {
    id      = aws_launch_template.nat.id
    version = aws_launch_template.nat.latest_version
  }

  tag {
    key                 = "Name"
    value               = "padelbook-nat-asg"
    propagate_at_launch = true
  }

  depends_on = [aws_route_table.private]
}

resource "aws_autoscaling_policy" "nat_cpu" {
  name                   = "padelbook-nat-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.nat.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 70
  }
}
