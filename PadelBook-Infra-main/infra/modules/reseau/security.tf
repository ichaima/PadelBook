# 1. ALB (Accessible par tout le monde sur port 80)
resource "aws_security_group" "alb" {
  name        = "padelbook-sg-alb"
  description = "ALB - point d entree Internet"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-alb" }
}

# 2. BASTION PUBLIC (SSH /32 uniquement, avec Agent Forwarding vers App & NAT)
resource "aws_security_group" "bastion" {
  name_prefix = "padelbook-sg-bastion-"
  description = "Bastion public : SSH restreint aux IP /32 autorisees"
  vpc_id      = aws_vpc.main.id

  dynamic "ingress" {
    for_each = var.admin_cidrs
    content {
      description = "SSH depuis un membre du groupe (/32)"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    description = "Rebond SSH et sorties controlees"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-bastion" }
}

# 3. APP (Machines privees : HTTP ALB + SSH Bastion uniquement)
resource "aws_security_group" "app" {
  name        = "padelbook-sg-app"
  description = "Instances applicatives privees"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  ingress {
    description     = "SSH uniquement depuis le Bastion public"
    from_port       = 22
    to_port         = 22
    protocol        = "tcp"
    security_groups = [aws_security_group.bastion.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-app" }
}

# 4. DB (Base de donnees RDS : 3306 depuis sg-app uniquement)
resource "aws_security_group" "db" {
  name        = "padelbook-sg-db"
  description = "Base de donnees RDS"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 3306
    to_port         = 3306
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-db" }
}

# 5. NAT ASG (Trafic interne du VPC + SSH uniquement depuis le Bastion, aucun SSH public)
resource "aws_security_group" "nat" {
  name_prefix = "padelbook-sg-nat-"
  description = "NAT ASG : trafic sortant du VPC uniquement (SSH via Bastion)"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "Trafic venant du VPC"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [aws_vpc.main.cidr_block]
  }

  egress {
    description = "Vers Internet"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-nat" }
}
