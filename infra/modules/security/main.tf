# 1. sg-alb : Inbound 80 from Internet, outbound 80 uniquement vers Frontend/Backend
resource "aws_security_group" "alb" {
  name        = "${var.project_name}-sg-alb"
  description = "Port 80 open to Internet"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTP from Internet"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "${var.project_name}-sg-alb" }
}

resource "aws_vpc_security_group_egress_rule" "alb_to_front" {
  security_group_id            = aws_security_group.alb.id
  referenced_security_group_id = aws_security_group.front.id
  from_port                    = 80
  to_port                      = 80
  ip_protocol                  = "tcp"
  description                  = "HTTP vers instances Frontend"
}

resource "aws_vpc_security_group_egress_rule" "alb_to_app" {
  security_group_id            = aws_security_group.alb.id
  referenced_security_group_id = aws_security_group.app.id
  from_port                    = 80
  to_port                      = 80
  ip_protocol                  = "tcp"
  description                  = "HTTP vers instances Backend (/api/*, /media/*)"
}

# 2. sg-front : HTTP 80 depuis ALB uniquement, HTTPS/HTTP sortant pour paquets et logs
resource "aws_security_group" "front" {
  name        = "${var.project_name}-sg-front"
  description = "Frontend accessible from ALB only"
  vpc_id      = var.vpc_id

  ingress {
    description     = "HTTP from ALB only"
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  tags = { Name = "${var.project_name}-sg-front" }
}

resource "aws_vpc_security_group_egress_rule" "front_https" {
  security_group_id = aws_security_group.front.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
  description       = "HTTPS sortant (dnf, git, npm, CloudWatch Logs, SSM)"
}

resource "aws_vpc_security_group_egress_rule" "front_http" {
  security_group_id = aws_security_group.front.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
  description       = "HTTP sortant (miroirs dnf eventuels)"
}

# 3. sg-app : Backend accessible depuis ALB uniquement (flux sg-front -> sg-app inutile supprime)
resource "aws_security_group" "app" {
  name        = "${var.project_name}-sg-app"
  description = "Backend accessible from ALB and Frontend"
  vpc_id      = var.vpc_id

  ingress {
    description     = "API calls from ALB (path-based routing /api/*, /media/*)"
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  tags = { Name = "${var.project_name}-sg-app" }
}

resource "aws_vpc_security_group_egress_rule" "app_to_db" {
  security_group_id            = aws_security_group.app.id
  referenced_security_group_id = aws_security_group.db.id
  from_port                    = 3306
  to_port                      = 3306
  ip_protocol                  = "tcp"
  description                  = "MySQL vers RDS (sg-db) uniquement"
}

resource "aws_vpc_security_group_egress_rule" "app_https" {
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
  description       = "HTTPS sortant (S3 Endpoint, CloudWatch Logs, SES, SSM, PyPI/GitHub)"
}

resource "aws_vpc_security_group_egress_rule" "app_http" {
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
  description       = "HTTP sortant (miroirs dnf eventuels)"
}

# 4. sg-db : MySQL depuis sg-app uniquement, aucun flux sortant autorise
resource "aws_security_group" "db" {
  name        = "${var.project_name}-sg-db"
  description = "MySQL allowed from sg-app only"
  vpc_id      = var.vpc_id

  ingress {
    description     = "MySQL from Backend only"
    from_port       = 3306
    to_port         = 3306
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  tags = { Name = "${var.project_name}-sg-db" }
}