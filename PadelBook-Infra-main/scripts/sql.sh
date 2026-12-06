#!/usr/bin/env bash
# Lance une requete SQL sur la base RDS depuis un serveur prive (SSH via Bastion + Agent Forwarding).
# Usage : bash scripts/sql.sh "SELECT * FROM reservations;" [adresse-de-la-base]
set -euo pipefail
cd "$(dirname "$0")/../infra"
AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
KEY="${PEM:-$HOME/.ssh/labsuser.pem}"
[ -f "$KEY" ] || { echo "Cle introuvable : $KEY"; exit 1; }
chmod 600 "$KEY" 2>/dev/null || true

if [ -z "${SSH_AUTH_SOCK:-}" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi
ssh-add "$KEY" >/dev/null 2>&1 || true

SQL="$1"
HOSTARG="${2:-}"

BASTION=$(terraform output -raw bastion_public_ip | tr -d '\r')
ASG=$(terraform output -raw asg_name | tr -d '\r')
APP=$("$AWS" ec2 describe-instances --region us-east-1 \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[0].Instances[0].PrivateIpAddress' --output text | tr -d '\r')

OPTS="-A -o ForwardAgent=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
REMOTE="sudo env HOSTX='$HOSTARG' bash -c '. /etc/padelbook/db.env; export MYSQL_PWD=\"\$DB_PASSWORD\"; mysql -t -h \"\${HOSTX:-\$DB_HOST}\" -u \"\$DB_USER\" \"\$DB_NAME\"'"

ssh $OPTS \
  -o ProxyCommand="ssh $OPTS -W %h:%p ec2-user@$BASTION" \
  "ec2-user@$APP" "$REMOTE" <<< "$SQL"
