# 1. ALB (Point d'entree HTTP unique ; sortie uniquement vers sous-reseaux prives app :80)
resource "aws_security_group" "alb" {
  name        = "padelbook-sg-alb"
  description = "ALB - entree Internet HTTP 80, sortie restreinte vers App :80"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "Trafic web public HTTP (pas de domaine HTTPS en Learner Lab)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Transmission HTTP et healthcheck vers les sous-reseaux prives App uniquement"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.private_app_a.cidr_block, aws_subnet.private_app_b.cidr_block]
  }

  tags = { Name = "sg-alb" }
}

# 2. BASTION PUBLIC (SSH /32 uniquement, sortie limitee au rebond SSH :22 et HTTPS :443)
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
    description = "Rebond SSH (-A) vers les instances privees App et NAT"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.main.cidr_block]
  }

  egress {
    description = "API AWS (padelbook-hosts) et CloudWatch Logs"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Mises a jour paquets OS (dnf)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-bastion" }
}

# 3. APP (Machines privees : HTTP ALB + SSH Bastion ; sortie MySQL data + HTTPS/HTTP)
resource "aws_security_group" "app" {
  name        = "padelbook-sg-app"
  description = "Instances applicatives privees"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "Trafic HTTP venant uniquement de l ALB"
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
    description = "Requetes MySQL uniquement vers les sous-reseaux prives Data"
    from_port   = 3306
    to_port     = 3306
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.private_data_a.cidr_block, aws_subnet.private_data_b.cidr_block]
  }

  egress {
    description = "S3 VPCE, CloudWatch Logs/Metrics et paquets PyPI/OS via NAT (HTTPS)"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Depots paquets HTTP via NAT"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-app" }
}

# 4. DB (Base RDS : 3306 depuis sg-app uniquement ; ZERO sortie initiee)
resource "aws_security_group" "db" {
  name        = "padelbook-sg-db"
  description = "Base de donnees RDS (aucun egress necessaire car SG stateful)"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "MySQL 3306 depuis les serveurs App uniquement"
    from_port       = 3306
    to_port         = 3306
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  tags = { Name = "sg-db" }
}

# 5. NAT ASG (Relais sortant pour sous-reseaux app + SSH Bastion ; sortie 80/443/123)
resource "aws_security_group" "nat" {
  name_prefix = "padelbook-sg-nat-"
  description = "NAT ASG : trafic sortant des sous-reseaux App uniquement + SSH depuis Bastion"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "Trafic sortant venant des sous-reseaux prives App uniquement"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [aws_subnet.private_app_a.cidr_block, aws_subnet.private_app_b.cidr_block]
  }

  ingress {
    description     = "Administration SSH uniquement depuis le Bastion"
    from_port       = 22
    to_port         = 22
    protocol        = "tcp"
    security_groups = [aws_security_group.bastion.id]
  }

  egress {
    description = "Relais HTTPS vers Internet (PyPI, depots AL2023, API AWS)"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Relais HTTP vers Internet (depots OS)"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    description = "Synchronisation horloge NTP"
    from_port   = 123
    to_port     = 123
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "sg-nat" }
}
