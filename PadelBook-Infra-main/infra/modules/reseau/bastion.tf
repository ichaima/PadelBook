# Bastion public dedie avec SSH Agent Forwarding (aucune cle .pem stockee sur le serveur)
resource "aws_instance" "bastion" {
  ami                         = data.aws_ami.amazon_linux_2023.id
  instance_type               = "t3.micro"
  subnet_id                   = aws_subnet.public_a.id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.bastion.id]
  key_name                    = var.key_name
  iam_instance_profile        = "LabInstanceProfile"

  credit_specification {
    cpu_credits = "standard"
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = 8
    encrypted   = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  user_data = <<-EOF
    #!/bin/bash
    set -euxo pipefail

    # Verifier et activer explicitement SSH Agent Forwarding
    grep -q '^AllowAgentForwarding' /etc/ssh/sshd_config \
      && sed -i 's/^AllowAgentForwarding.*/AllowAgentForwarding yes/' /etc/ssh/sshd_config \
      || echo 'AllowAgentForwarding yes' >> /etc/ssh/sshd_config
    grep -q '^AllowTcpForwarding' /etc/ssh/sshd_config \
      && sed -i 's/^AllowTcpForwarding.*/AllowTcpForwarding yes/' /etc/ssh/sshd_config \
      || echo 'AllowTcpForwarding yes' >> /etc/ssh/sshd_config
    systemctl restart sshd

    cat > /usr/local/bin/padelbook-hosts <<'SH'
#!/bin/bash
echo "=== Instances App (padelbook-app-asg) ==="
aws ec2 describe-instances --region ${var.region} \
  --filters "Name=tag:aws:autoscaling:groupName,Values=padelbook-asg" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].[InstanceId,Placement.AvailabilityZone,PrivateIpAddress]' --output table
echo "=== Instances NAT (padelbook-nat-asg) ==="
aws ec2 describe-instances --region ${var.region} \
  --filters "Name=tag:aws:autoscaling:groupName,Values=padelbook-nat-asg" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].[InstanceId,Placement.AvailabilityZone,PrivateIpAddress,PublicIpAddress]' --output table
SH
    chmod +x /usr/local/bin/padelbook-hosts

    cat > /etc/motd <<'MOTD'
====================================================================
 PadelBook Bastion Public (SSH Agent Forwarding actif : ssh -A)
 Aucune cle privee .pem ne doit etre copiee sur ce Bastion.
 Commandes utiles :
   padelbook-hosts        -> afficher les IP privees App & NAT
   ssh ec2-user@<IP_PRIVEE> -> rebondir via votre ssh-agent local
====================================================================
MOTD

    # Remonter les journaux systeme et SSH du Bastion dans CloudWatch (/padelbook/system)
    for i in $(seq 1 10); do
      dnf install -y rsyslog amazon-cloudwatch-agent && break || sleep 10
    done
    systemctl enable --now rsyslog
    touch /var/log/messages /var/log/secure
    cat > /opt/aws/amazon-cloudwatch-agent/etc/config.json <<'JSON'
{
  "logs": {
    "logs_collected": {
      "files": {
        "collect_list": [
          {"file_path": "/var/log/messages", "log_group_name": "/padelbook/system", "log_stream_name": "bastion/{instance_id}/messages"},
          {"file_path": "/var/log/secure", "log_group_name": "/padelbook/system", "log_stream_name": "bastion/{instance_id}/secure"}
        ]
      }
    }
  }
}
JSON
    /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json
  EOF

  user_data_replace_on_change = true
  depends_on                  = [aws_cloudwatch_log_group.system]

  tags = { Name = "padelbook-bastion" }
}
