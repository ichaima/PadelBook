#!/usr/bin/env bash
# Affiche les ressources AWS PadelBook actuellement actives et leur cout horaire estime
# pour proteger le credit AWS Academy Learner Lab (50$).
set -euo pipefail

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

"$AWS" sts get-caller-identity >/dev/null || { echo "Identifiants AWS absents ou expires."; exit 1; }
ACCOUNT=$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')

EC2_COUNT=$("$AWS" ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:Projet,Values=padelbook" "Name=instance-state-name,Values=pending,running" \
  --query 'length(Reservations[].Instances[])' --output text | tr -d '\r')
ALB_COUNT=$("$AWS" elbv2 describe-load-balancers --region "$REGION" \
  --query "length(LoadBalancers[?contains(LoadBalancerName,'padelbook')])" --output text 2>/dev/null | tr -d '\r' || echo 0)
RDS_COUNT=$("$AWS" rds describe-db-instances --region "$REGION" \
  --query "length(DBInstances[?contains(DBInstanceIdentifier,'padelbook')])" --output text 2>/dev/null | tr -d '\r' || echo 0)
RDS_MULTIAZ=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
  --query "DBInstances[0].MultiAZ" --output text 2>/dev/null | tr -d '\r' || echo "False")
SNAP_COUNT=$("$AWS" rds describe-db-snapshots --snapshot-type manual --region "$REGION" \
  --query "length(DBSnapshots[?starts_with(DBSnapshotIdentifier,'padelbook-manuel-')])" --output text 2>/dev/null | tr -d '\r' || echo 0)

echo "== Etat du compte Learner Lab ($ACCOUNT / $REGION) =="
echo "  Instances EC2 actives (App ASG + NAT ASG + Bastion) : $EC2_COUNT"
echo "  Application Load Balancer                           : $ALB_COUNT"
echo "  Base RDS MySQL (Multi-AZ=$RDS_MULTIAZ)              : $RDS_COUNT"
echo "  Snapshots RDS manuels conserves                     : $SNAP_COUNT"
echo "  Buckets S3                                          : padelbook-app-$ACCOUNT, padelbook-tfstate-$ACCOUNT"

COST=$(awk -v ec2="$EC2_COUNT" -v alb="$ALB_COUNT" -v rds="$RDS_COUNT" -v maz="$RDS_MULTIAZ" \
  'BEGIN { rds_rate = (maz == "True") ? 0.037 : 0.0202; printf "%.4f", ec2*0.0104 + alb*0.0305 + rds*rds_rate + (alb+ec2 > 0 ? 0.015 : 0) }')
echo
echo "Cout horaire estime actuel : ~${COST} $/h"
if [ "$EC2_COUNT" = "0" ] && [ "$ALB_COUNT" = "0" ] && [ "$RDS_COUNT" = "0" ]; then
  echo "Statut : PROPRE (aucune ressource compute/reseau facturee)."
else
  echo "Rappel : lancez 'bash scripts/destroy.sh' en fin de seance pour proteger vos 50$."
fi
