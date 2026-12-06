#!/usr/bin/env bash
# Detruit TOUTE l'infrastructure (a lancer en FIN DE CHAQUE SEANCE pour proteger vos 50$).
# Option : --no-snapshot pour detruire sans creer de snapshot RDS manuel.
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR/infra"

TAKE_SNAPSHOT=1
if [ "${1:-}" = "--no-snapshot" ]; then
  TAKE_SNAPSHOT=0
fi

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

"$AWS" sts get-caller-identity >/dev/null || { echo "Identifiants AWS absents ou expires."; exit 1; }
[ -f backend.hcl ] || { echo "backend.hcl manquant : lancez d'abord bash scripts/bootstrap-state.sh"; exit 1; }

START=$(date +%s)
if [ "$TAKE_SNAPSHOT" = "1" ]; then
  STATUS=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db \
    --region "$REGION" --query 'DBInstances[0].DBInstanceStatus' --output text 2>/dev/null || true)
  if [ "$STATUS" = "available" ]; then
    SNAP="padelbook-manuel-$(date +%Y%m%d-%H%M)"
    echo "Creation du snapshot $SNAP (2 a 5 minutes)..."
    "$AWS" rds create-db-snapshot --db-instance-identifier padelbook-db \
      --db-snapshot-identifier "$SNAP" --region "$REGION" >/dev/null
    "$AWS" rds wait db-snapshot-available --db-snapshot-identifier "$SNAP" --region "$REGION"
    echo "Snapshot $SNAP pret."
    echo "$(date -u +%FT%TZ) | snapshot | $SNAP" >> ../docs/journal-destructions.md
  else
    echo "Pas de base disponible (statut : ${STATUS:-aucune}) : pas de snapshot."
  fi
else
  echo "Option --no-snapshot : aucun snapshot RDS cree."
fi

terraform init -input=false -reconfigure -backend-config=backend.hcl
terraform destroy -input=false -auto-approve -var-file=env/dev.tfvars -var='admin_cidrs=["127.0.0.1/32"]'
END=$(date +%s)
echo "$(date -u +%FT%TZ) | destroy | $(( END-START )) s" >> ../docs/journal-destructions.md

echo
echo "== Verification complete des ressources facturees =="
EC2=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:Projet,Values=padelbook" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[].Instances[].InstanceId' --output text | tr -d '\r')
NATGW=$("$AWS" ec2 describe-nat-gateways --region "$REGION" \
  --filter "Name=tag:Projet,Values=padelbook" "Name=state,Values=available,pending" \
  --query 'NatGateways[].NatGatewayId' --output text | tr -d '\r')
ALB=$("$AWS" elbv2 describe-load-balancers --region "$REGION" \
  --query "LoadBalancers[?contains(LoadBalancerName,'padelbook')].LoadBalancerArn" --output text 2>/dev/null | tr -d '\r' || true)
RDS=$("$AWS" rds describe-db-instances --region "$REGION" \
  --query "DBInstances[?contains(DBInstanceIdentifier,'padelbook')].DBInstanceIdentifier" --output text 2>/dev/null | tr -d '\r' || true)
VOLS=$("$AWS" ec2 describe-volumes --region "$REGION" \
  --filters "Name=tag:Projet,Values=padelbook" "Name=status,Values=available" \
  --query 'Volumes[].VolumeId' --output text | tr -d '\r')

if [ -z "$EC2$NATGW$ALB$RDS$VOLS" ]; then
  echo "OK : 0 instance EC2, 0 NAT Gateway, 0 ALB, 0 RDS, 0 volume EBS orphelin."
  echo "Cout horaire courant PadelBook : 0.00 $/h."
else
  echo "ATTENTION, il reste des ressources facturees :"
  echo "  EC2: $EC2  NATGW: $NATGW  ALB: $ALB  RDS: $RDS  EBS: $VOLS"
  exit 1
fi
