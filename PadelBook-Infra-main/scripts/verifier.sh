#!/usr/bin/env bash
# Verification complete de la plateforme PadelBook sur AWS :
#   1. Sante ALB (/health -> 200)
#   2. Repartition Multi-AZ entre serveurs App (X-Instance-Id / X-Availability-Zone)
#   3. Auto Scaling Group NAT actif + route privee 0.0.0.0/0 + sortie Internet App
#   4. Base RDS Multi-AZ Standby & connectivite App -> RDS
#   5. Bastion public SSH Agent Forwarding pret
set -uo pipefail
cd "$(dirname "$0")/../infra"
export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

ALB=$(terraform output -raw alb_dns_name | tr -d '\r')
ASG=$(terraform output -raw asg_name | tr -d '\r')
NAT_ASG=$(terraform output -raw nat_asg_name | tr -d '\r')
BASTION=$(terraform output -raw bastion_public_ip | tr -d '\r')
RT_PRIV=$(terraform output -raw private_route_table_id | tr -d '\r')

echo "== 1. Attente de l'ALB (jusqu'a 8 minutes) : http://$ALB/health"
OK=0
for i in $(seq 1 48); do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "http://$ALB/health")
  if [ "$CODE" = "200" ]; then OK=1; break; fi
  echo "   essai $i : HTTP $CODE (normal pendant les premieres minutes)"
  sleep 10
done
[ "$OK" = "1" ] || { echo "L'ALB ne repond pas : verifiez les logs CloudWatch ou /var/log/cloud-init-output.log."; exit 1; }
echo "   OK : l'ALB repond 200."

echo
echo "== 2. Repartition de charge : 10 requetes (instances & zones)"
for i in $(seq 1 10); do
  HEADERS=$(curl -sI --max-time 5 "http://$ALB/health" | tr -d '\r')
  IID=$(echo "$HEADERS" | awk -F': ' 'tolower($1)=="x-instance-id"{print $2}')
  AZ=$(echo "$HEADERS" | awk -F': ' 'tolower($1)=="x-availability-zone"{print $2}')
  echo "  requete $i : Instance ${IID:-?} - Zone ${AZ:-?}"
done

echo
echo "== 3. Auto Scaling NAT ($NAT_ASG) & route privee ($RT_PRIV)"
NAT_ID=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$NAT_ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[0].Instances[0].InstanceId' --output text | tr -d '\r')
ROUTE_NAT=$("$AWS" ec2 describe-route-tables --route-table-ids "$RT_PRIV" --region "$REGION" \
  --query "RouteTables[0].Routes[?DestinationCidrBlock=='0.0.0.0/0'].InstanceId | [0]" --output text | tr -d '\r')
echo "  Instance NAT active : ${NAT_ID:-aucune} | Cible route 0.0.0.0/0 : ${ROUTE_NAT:-aucune}"

ID=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[0].Instances[0].InstanceId' --output text | tr -d '\r')
"$AWS" ec2 get-console-output --instance-id "$ID" --latest --region "$REGION" --output text \
  | grep "PADELBOOK-L4-OK" || echo "  Sortie NAT L4 : journal console AWS en attente (1 a 3 min)."

echo
echo "== 4. Base RDS Multi-AZ Standby & connexion depuis App"
"$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
  --query 'DBInstances[0].{Status:DBInstanceStatus,MultiAZ:MultiAZ,PrimaryAZ:AvailabilityZone,StandbyAZ:SecondaryAvailabilityZone}' --output table
"$AWS" ec2 get-console-output --instance-id "$ID" --latest --region "$REGION" --output text \
  | grep "PADELBOOK-L5-OK" || echo "  Connexion RDS L5 : journal console AWS en attente."

echo
echo "== 5. Bastion public (SSH Agent Forwarding) =="
echo "  Bastion IP : $BASTION | Commande : bash scripts/ssh-bastion.sh"

echo
echo "== 6. Audit de conformite Python (Boto3) =="
PY="$(command -v python3 || command -v python || true)"
if [ -n "$PY" ] && "$PY" -c "import boto3" 2>/dev/null; then
  "$PY" ../scripts/padelbook_ops.py audit || true
else
  echo "  (Optionnel) Installez boto3 pour l'audit auto : pip install -r scripts/requirements.txt"
fi
