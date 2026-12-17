data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}


resource "aws_lb" "main" {
  name               = "${var.project_name}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [var.alb_security_group_id]
  subnets            = var.public_subnet_ids
  tags               = { Name = "${var.project_name}-alb" }
}


resource "aws_lb_target_group" "frontend" {
  name        = "${var.project_name}-tg-front"
  port        = 80
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "instance"

  # Health Check 

  health_check {
    path                = "/"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }

  tags = { Name = "${var.project_name}-tg-front" }
}


resource "aws_lb_target_group" "backend" {
  name        = "${var.project_name}-tg-back"
  port        = 80
  protocol    = "HTTP"
  vpc_id      = var.vpc_id
  target_type = "instance"

  health_check {
    path                = "/api/v1/health"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 15
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  tags = { Name = "${var.project_name}-tg-back" }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.frontend.arn
  }
}


resource "aws_lb_listener_rule" "api_to_backend" {
  listener_arn = aws_lb_listener.http.arn
  priority     = 10

  condition {
    path_pattern {
      values = ["/api/*", "/media/*"]
    }
  }

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }
}


resource "aws_launch_template" "frontend" {
  name_prefix   = "${var.project_name}-lt-front-"
  image_id      = data.aws_ami.amazon_linux_2023.id
  instance_type = "t3.micro"

  vpc_security_group_ids = [var.front_security_group_id]

  iam_instance_profile {
    name = "LabInstanceProfile"
  }

  metadata_options {
    http_tokens = "required"
  }

  # Script exécuté au démarrage de chaque instance Frontend
  user_data = base64encode(<<-EOF
    #!/bin/bash
    set -euxo pipefail
    dnf install -y nginx git nodejs npm rsyslog amazon-cloudwatch-agent || dnf install -y nginx git nodejs npm
    systemctl enable --now rsyslog || true

    # Swap 1 Go pour eviter OOM lors du build Angular sur t3.micro
    if [ ! -f /swapfile ]; then
      dd if=/dev/zero of=/swapfile bs=1M count=1024
      chmod 600 /swapfile
      mkswap /swapfile
      swapon /swapfile
    fi

    TOKEN=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
    META="http://169.254.169.254/latest/meta-data"
    AZ_NAME=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" $META/placement/availability-zone)
    INSTANCE_ID=$(curl -s -H "X-aws-ec2-metadata-token: $TOKEN" $META/instance-id)

    BUILT=false
    if git clone --depth 1 "${var.repo_url}" /opt/darmate; then
      FRONT_DIR=""
      if [ -f /opt/darmate/DarMate/frontend/package.json ]; then
        FRONT_DIR="/opt/darmate/DarMate/frontend"
      elif [ -f /opt/darmate/frontend/package.json ]; then
        FRONT_DIR="/opt/darmate/frontend"
      fi

      if [ -n "$FRONT_DIR" ]; then
        cd "$FRONT_DIR"
        if npm install --no-audit --no-fund && npx ng build --configuration production; then
          DIST_DIR=$(find dist -type d -name browser | head -n 1)
          if [ -z "$DIST_DIR" ]; then
            DIST_DIR=$(find dist -maxdepth 2 -mindepth 1 -type d | head -n 1)
          fi
          if [ -n "$DIST_DIR" ]; then
            rm -rf /usr/share/nginx/html/*
            cp -r "$DIST_DIR"/* /usr/share/nginx/html/
            BUILT=true
          fi
        fi
      fi
    fi

    if [ "$BUILT" = "false" ]; then
      cat <<HTML > /usr/share/nginx/html/index.html
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <title>DarMate — Frontend</title>
      <style>
        body { font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #f8fafc; padding: 40px; }
        .card { background: #1e293b; border-radius: 12px; padding: 30px; max-width: 650px; margin: auto; border: 1px solid #334155; }
        h1 { color: #38bdf8; margin-top: 0; }
        .badge-front { background: #2563eb; color: white; padding: 6px 14px; border-radius: 6px; font-weight: bold; }
        .row { margin: 15px 0; font-size: 16px; }
        .val { color: #facc15; font-family: monospace; font-weight: bold; }
      </style>
    </head>
    <body>
      <div class="card">
        <h1>DarMate</h1>
        <p><span class="badge-front">FRONTEND</span> Couche presentation</p>
        <hr style="border-color: #334155;">
        <div class="row">Instance ID : <span class="val">$${INSTANCE_ID}</span></div>
        <div class="row">Zone de Disponibilite : <span class="val">$${AZ_NAME}</span></div>
      </div>
    </body>
    </html>
    HTML
    fi

    cat << 'NGINX' > /etc/nginx/conf.d/darmate.conf
    server {
        listen 80 default_server;
        root /usr/share/nginx/html;
        index index.html;

        location / {
            try_files $uri $uri/ /index.html;
        }
    }
    NGINX
    rm -f /etc/nginx/conf.d/default.conf || true
    setsebool -P httpd_can_network_connect 1 || true

    systemctl enable --now nginx

    # Envoi des journaux Frontend (nginx) et systeme vers CloudWatch Logs
    if [ -x /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl ]; then
      cat << CWCFG > /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json
    {
      "logs": {
        "logs_collected": {
          "files": {
            "collect_list": [
              {
                "file_path": "/var/log/nginx/access.log",
                "log_group_name": "${var.frontend_log_group_name}",
                "log_stream_name": "{instance_id}/nginx-access"
              },
              {
                "file_path": "/var/log/nginx/error.log",
                "log_group_name": "${var.frontend_log_group_name}",
                "log_stream_name": "{instance_id}/nginx-error"
              },
              {
                "file_path": "/var/log/messages",
                "log_group_name": "${var.system_log_group_name}",
                "log_stream_name": "{instance_id}/frontend-messages"
              },
              {
                "file_path": "/var/log/cloud-init-output.log",
                "log_group_name": "${var.system_log_group_name}",
                "log_stream_name": "{instance_id}/frontend-cloud-init"
              }
            ]
          }
        }
      }
    }
    CWCFG
      /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s -c file:/opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json || true
    fi
  EOF
  )

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "${var.project_name}-frontend" }
  }
}


resource "aws_launch_template" "backend" {
  name_prefix   = "${var.project_name}-lt-back-"
  image_id      = data.aws_ami.amazon_linux_2023.id
  instance_type = "t3.micro"

  vpc_security_group_ids = [var.app_security_group_id]

  iam_instance_profile {
    name = "LabInstanceProfile"
  }

  metadata_options {
    http_tokens = "required"
  }

  monitoring {
    enabled = true
  }

  user_data = base64encode(<<-EOF
    #!/bin/bash
    set -euxo pipefail
    dnf install -y python3.11 python3.11-pip git nginx mariadb105 rsyslog amazon-cloudwatch-agent || dnf install -y python3.11 python3.11-pip git nginx mariadb105
    systemctl enable --now rsyslog || true

    git clone --depth 1 "${var.repo_url}" /opt/darmate

    BACK_DIR="/opt/darmate/backend"
    DB_SQL="/opt/darmate/database/schema.sql"
    if [ -d /opt/darmate/DarMate/backend ]; then
      BACK_DIR="/opt/darmate/DarMate/backend"
      DB_SQL="/opt/darmate/DarMate/database/schema.sql"
    fi

    cd "$BACK_DIR"
    python3.11 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt boto3 pillow

    cat << 'ENVEOF' > "$BACK_DIR/.env"
    APP_NAME=DarMate API
    ENVIRONMENT=production
    DB_HOST=${var.db_address}
    DB_PORT=3306
    DB_USER=${var.db_username}
    DB_PASSWORD=${var.db_password}
    DB_NAME=${var.db_name}
    JWT_SECRET_KEY=${var.jwt_secret_key}
    JWT_ALGORITHM=HS256
    ACCESS_TOKEN_EXPIRE_MINUTES=15
    REFRESH_TOKEN_EXPIRE_DAYS=7
    COOKIE_SECURE=false
    COOKIE_SAMESITE=lax
    RATE_LIMIT_ENABLED=true
    CORS_ORIGINS=["http://${aws_lb.main.dns_name}"]
    FRONTEND_URL=http://${aws_lb.main.dns_name}
    UPLOAD_DIR=uploads
    STORAGE_BACKEND=s3
    S3_BUCKET_NAME=${var.s3_bucket_name}
    AWS_REGION=${var.aws_region}
    EMAIL_BACKEND=${var.ses_sender_email != "" ? "ses" : "console"}
    SES_SENDER_EMAIL=${var.ses_sender_email}
    ADMIN_EMAIL=admin@darmate.tn
    ADMIN_PASSWORD=${var.admin_password}
    ENVEOF
    chmod 600 "$BACK_DIR/.env"

    # Migration & seed idempotents sur RDS (delai aleatoire pour eviter conflit entre 2 instances)
    sleep $((RANDOM % 8))
    .venv/bin/alembic upgrade head || ( [ -f "$DB_SQL" ] && mysql -h "${var.db_address}" -u "${var.db_username}" -p"${var.db_password}" "${var.db_name}" < "$DB_SQL" && .venv/bin/alembic stamp head ) || true
    .venv/bin/python -m app.scripts.seed || true

    cat << UNIT > /etc/systemd/system/darmate-backend.service
    [Unit]
    Description=DarMate FastAPI Backend
    After=network.target

    [Service]
    User=root
    WorkingDirectory=$BACK_DIR
    ExecStart=$BACK_DIR/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
    Restart=always
    StandardOutput=append:/var/log/darmate-backend.log
    StandardError=append:/var/log/darmate-backend.log

    [Install]
    WantedBy=multi-user.target
    UNIT

    cat << 'NGINX' > /etc/nginx/conf.d/darmate-api.conf
    server {
        listen 80 default_server;
        client_max_body_size 15M;

        location / {
            proxy_pass http://127.0.0.1:8000;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
    NGINX
    rm -f /etc/nginx/conf.d/default.conf || true
    setsebool -P httpd_can_network_connect 1 || true

    systemctl daemon-reload
    systemctl enable --now darmate-backend
    systemctl enable --now nginx

    # Configuration CloudWatch Logs Agent (journaux applicatifs + nginx + systeme)
    if [ -x /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl ]; then
      cat << CWCFG > /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json
    {
      "logs": {
        "logs_collected": {
          "files": {
            "collect_list": [
              {
                "file_path": "/var/log/darmate-backend.log",
                "log_group_name": "${var.backend_log_group_name}",
                "log_stream_name": "{instance_id}/app"
              },
              {
                "file_path": "/var/log/nginx/access.log",
                "log_group_name": "${var.backend_log_group_name}",
                "log_stream_name": "{instance_id}/nginx-access"
              },
              {
                "file_path": "/var/log/nginx/error.log",
                "log_group_name": "${var.backend_log_group_name}",
                "log_stream_name": "{instance_id}/nginx-error"
              },
              {
                "file_path": "/var/log/messages",
                "log_group_name": "${var.system_log_group_name}",
                "log_stream_name": "{instance_id}/backend-messages"
              },
              {
                "file_path": "/var/log/cloud-init-output.log",
                "log_group_name": "${var.system_log_group_name}",
                "log_stream_name": "{instance_id}/backend-cloud-init"
              }
            ]
          }
        }
      }
    }
    CWCFG
      /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s -c file:/opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json || true
    fi
  EOF
  )

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "${var.project_name}-backend" }
  }
}


resource "aws_autoscaling_policy" "frontend_cpu" {
  name                   = "${var.project_name}-frontend-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.frontend.name
  policy_type            = "TargetTrackingScaling"
  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 60
  }
}
resource "aws_autoscaling_group" "frontend" {
  name                = "${var.project_name}-asg-frontend"
  vpc_zone_identifier = var.public_subnet_ids

  target_group_arns = [aws_lb_target_group.frontend.arn]

  min_size         = 2
  max_size         = 4
  desired_capacity = 2

  launch_template {
    id      = aws_launch_template.frontend.id
    version = "$Latest"
  }


  health_check_type         = "ELB"
  health_check_grace_period = 300

  tag {
    key                 = "Name"
    value               = "${var.project_name}-frontend"
    propagate_at_launch = true
  }
}



resource "aws_autoscaling_policy" "backend_cpu" {
  name                   = "${var.project_name}-backend-cpu-target"
  autoscaling_group_name = aws_autoscaling_group.backend.name
  policy_type            = "TargetTrackingScaling"
  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 60
  }
}

resource "aws_autoscaling_group" "backend" {
  name                = "${var.project_name}-asg-backend"
  vpc_zone_identifier = var.app_private_subnet_ids #

  target_group_arns = [aws_lb_target_group.backend.arn]

  min_size         = 2
  max_size         = 4
  desired_capacity = 2

  launch_template {
    id      = aws_launch_template.backend.id
    version = "$Latest"
  }

  health_check_type         = "ELB"
  health_check_grace_period = 300

  tag {
    key                 = "Name"
    value               = "${var.project_name}-backend"
    propagate_at_launch = true
  }
}
