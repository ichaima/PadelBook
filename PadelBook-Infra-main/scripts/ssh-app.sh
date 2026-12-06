#!/usr/bin/env bash
# Lance une commande sur les serveurs prives via le Bastion public avec SSH Agent Forwarding (-A).
# Usage : bash scripts/ssh-app.sh un|tous "commande"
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

MODE="$1"
CMD="$2"
BASTION=$(terraform output -raw bastion_public_ip | tr -d '\r')
ASG=$(terraform output -raw asg_name | tr -d '\r')
IPS=$("$AWS" ec2 describe-instances --region us-east-1 \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].PrivateIpAddress' --output text | tr -d '\r')

OPTS="-A -o ForwardAgent=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
for IP in $IPS; do
  echo "== serveur $IP (via Bastion $BASTION, SSH Agent)"
  ssh $OPTS \
    -o ProxyCommand="ssh $OPTS -W %h:%p ec2-user@$BASTION" \
    "ec2-user@$IP" "$CMD"
  if [ "$MODE" = "un" ]; then break; fi
done
