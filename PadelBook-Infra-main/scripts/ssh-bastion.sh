#!/usr/bin/env bash
# Connexion SSH au Bastion public avec SSH Agent Forwarding (-A).
# Aucune cle .pem n'est copiee sur le Bastion : l'agent local authentifie les rebonds vers App et NAT.
# Usage :
#   bash scripts/ssh-bastion.sh                -> shell interactif sur le Bastion
#   bash scripts/ssh-bastion.sh info           -> affiche les IP du Bastion, NAT ASG et App ASG
#   bash scripts/ssh-bastion.sh app [un|all]   -> shell ou liste sur une instance privee App
#   bash scripts/ssh-bastion.sh nat            -> shell sur l'instance NAT active
set -euo pipefail
cd "$(dirname "$0")/../infra"

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
KEY="${PEM:-$HOME/.ssh/labsuser.pem}"
[ -f "$KEY" ] || { echo "Cle privee introuvable : $KEY (export PEM=/chemin/cle.pem)"; exit 1; }
chmod 600 "$KEY" 2>/dev/null || true

# Demarrer ssh-agent si absent et charger la cle en memoire uniquement
if [ -z "${SSH_AUTH_SOCK:-}" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi
ssh-add -l 2>/dev/null | grep -q "$(ssh-keygen -lf "$KEY" 2>/dev/null | awk '{print $2}' || echo __none__)" || ssh-add "$KEY" >/dev/null

BASTION=$(terraform output -raw bastion_public_ip | tr -d '\r')
ASG=$(terraform output -raw asg_name | tr -d '\r')
NAT_ASG=$(terraform output -raw nat_asg_name | tr -d '\r')

APP_IPS=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].PrivateIpAddress' --output text | tr -d '\r')
NAT_IP=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$NAT_ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[0].Instances[0].PrivateIpAddress' --output text | tr -d '\r')

OPTS="-A -o ForwardAgent=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
TARGET="${1:-shell}"

case "$TARGET" in
  info)
    echo "Bastion public (SSH -A) : ec2-user@${BASTION}"
    echo "NAT ASG ($NAT_ASG)       : ${NAT_IP:-aucune}"
    echo "App ASG ($ASG)           : ${APP_IPS:-aucune}"
    echo
    echo "Exemple manuel SSH Agent Forwarding :"
    echo "  ssh-add $KEY"
    echo "  ssh -A ec2-user@${BASTION}"
    echo "  (puis depuis le Bastion) ssh ec2-user@<IP_PRIVEE>"
    ;;
  shell)
    echo "Connexion au Bastion public ($BASTION) avec SSH Agent Forwarding (-A)..."
    exec ssh $OPTS "ec2-user@$BASTION"
    ;;
  app)
    FIRST_IP=$(echo "$APP_IPS" | awk '{print $1}')
    [ -n "$FIRST_IP" ] && [ "$FIRST_IP" != "None" ] || { echo "Aucune instance App active."; exit 1; }
    echo "Rebond Bastion ($BASTION) -> App ($FIRST_IP) via SSH Agent..."
    exec ssh $OPTS -o ProxyCommand="ssh $OPTS -W %h:%p ec2-user@$BASTION" "ec2-user@$FIRST_IP"
    ;;
  nat)
    [ -n "$NAT_IP" ] && [ "$NAT_IP" != "None" ] || { echo "Aucune instance NAT active."; exit 1; }
    echo "Rebond Bastion ($BASTION) -> NAT ($NAT_IP) via SSH Agent..."
    exec ssh $OPTS -o ProxyCommand="ssh $OPTS -W %h:%p ec2-user@$BASTION" "ec2-user@$NAT_IP"
    ;;
  *)
    echo "Usage : bash scripts/ssh-bastion.sh [shell|info|app|nat]"
    exit 1
    ;;
esac
