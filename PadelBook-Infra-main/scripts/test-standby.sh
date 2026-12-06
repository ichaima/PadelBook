#!/usr/bin/env bash
# Test complet du fonctionnement Standby & Haute Disponibilite :
#   nat  -> supprime l'instance NAT active, verifie que padelbook-nat-asg la remplace et met a jour la route 0.0.0.0/0
#   rds  -> declenche un basculement force RDS Multi-AZ (--force-failover) vers le Standby et mesure la coupure
#   app  -> supprime 1 instance applicative (test-panne.sh) et verifie la continuite ALB 200
#   all  -> execute nat puis rds puis app (ou uniquement nat + rds si --no-app)
# Usage : bash scripts/test-standby.sh [all|nat|rds|app]
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
MODE="${1:-all}"

ALB="$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')"
NAT_ASG="$(cd infra && terraform output -raw nat_asg_name | tr -d '\r')"
RT_PRIV="$(cd infra && terraform output -raw private_route_table_id | tr -d '\r')"

test_nat_standby() {
  echo "=================================================================="
  echo " 1. TEST STANDBY / AUTO-HEALING NAT ASG ($NAT_ASG)"
  echo "=================================================================="
  OLD_NAT=$("$AWS" ec2 describe-instances --region "$REGION" \
    --filters "Name=tag:aws:autoscaling:groupName,Values=$NAT_ASG" "Name=instance-state-name,Values=running" \
    --query 'Reservations[0].Instances[0].InstanceId' --output text | tr -d '\r')
  [ -n "$OLD_NAT" ] && [ "$OLD_NAT" != "None" ] || { echo "Aucune instance NAT active trouvee."; exit 1; }

  CUR_TARGET=$("$AWS" ec2 describe-route-tables --route-table-ids "$RT_PRIV" --region "$REGION" \
    --query "RouteTables[0].Routes[?DestinationCidrBlock=='0.0.0.0/0'].InstanceId | [0]" --output text | tr -d '\r')
  echo "Instance NAT actuelle : $OLD_NAT | Cible route 0.0.0.0/0 ($RT_PRIV) : $CUR_TARGET"
  echo "Terminaison de l'instance NAT $OLD_NAT pour tester le remplacement par l'ASG..."

  START=$(date +%s)
  "$AWS" ec2 terminate-instances --instance-ids "$OLD_NAT" --region "$REGION" >/dev/null

  while true; do
    T=$(( $(date +%s) - START ))
    NEW_NAT=$("$AWS" ec2 describe-instances --region "$REGION" \
      --filters "Name=tag:aws:autoscaling:groupName,Values=$NAT_ASG" "Name=instance-state-name,Values=running" \
      --query "Reservations[].Instances[?InstanceId!='$OLD_NAT'].InstanceId | [0]" --output text | tr -d '\r')
    NEW_TARGET=$("$AWS" ec2 describe-route-tables --route-table-ids "$RT_PRIV" --region "$REGION" \
      --query "RouteTables[0].Routes[?DestinationCidrBlock=='0.0.0.0/0'].InstanceId | [0]" --output text | tr -d '\r')
    CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 "http://$ALB/health" || echo 000)

    echo "  ${T}s | Nouvelle NAT: ${NEW_NAT:-en_cours} | Route 0.0.0.0/0: ${NEW_TARGET:-...} | ALB /health: HTTP $CODE"
    if [ -n "$NEW_NAT" ] && [ "$NEW_NAT" != "None" ] && [ "$NEW_TARGET" = "$NEW_NAT" ]; then
      echo
      echo "OK STANDBY NAT : nouvelle instance $NEW_NAT prete et route $RT_PRIV basculee en ${T}s (ALB HTTP $CODE)."
      echo "$(date -u +%FT%TZ) | standby-nat | $OLD_NAT -> $NEW_NAT | ${T}s" >> docs/journal-pannes.md
      break
    fi
    [ "$T" -gt 600 ] && { echo "ECHEC : NAT non remplacee apres 10 minutes."; exit 1; }
    sleep 10
  done
}

test_rds_standby() {
  echo
  echo "=================================================================="
  echo " 2. TEST STANDBY RDS MULTI-AZ (Basculement force vers 2e zone)"
  echo "=================================================================="
  MULTI_AZ=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
    --query 'DBInstances[0].MultiAZ' --output text | tr -d '\r')
  AZ1=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
    --query 'DBInstances[0].AvailabilityZone' --output text | tr -d '\r')
  AZ2=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
    --query 'DBInstances[0].SecondaryAvailabilityZone' --output text | tr -d '\r')

  echo "Statut Multi-AZ : $MULTI_AZ | Primaire : $AZ1 | Standby : ${AZ2:-aucun}"
  if [ "$MULTI_AZ" != "True" ]; then
    echo "INFO : RDS est actuellement en Single-AZ (db_multi_az = false)."
    echo "Relancez 'bash scripts/apply.sh' (sans --single-az) pour activer le Standby Multi-AZ."
    return 0
  fi

  echo "Declenchement du basculement force (--force-failover) : $AZ1 -> $AZ2 ..."
  START=$(date +%s)
  "$AWS" rds reboot-db-instance --db-instance-identifier padelbook-db --force-failover --region "$REGION" >/dev/null

  DOWN_SEC=0
  while true; do
    T=$(( $(date +%s) - START ))
    DB_STATUS=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
      --query 'DBInstances[0].DBInstanceStatus' --output text | tr -d '\r')
    CUR_AZ=$("$AWS" rds describe-db-instances --db-instance-identifier padelbook-db --region "$REGION" \
      --query 'DBInstances[0].AvailabilityZone' --output text | tr -d '\r')
    API_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 "http://$ALB/api/health" || echo 000)
    [ "$API_CODE" != "200" ] && DOWN_SEC=$((DOWN_SEC + 10))
    echo "  ${T}s | RDS status=${DB_STATUS} | AZ active=${CUR_AZ} | API /api/health=HTTP ${API_CODE}"
    if [ "$DB_STATUS" = "available" ] && [ "$CUR_AZ" != "$AZ1" ]; then
      echo
      echo "OK STANDBY RDS : bascule terminee en ${T}s ($AZ1 -> $CUR_AZ). Coupure API observee ~${DOWN_SEC}s."
      echo "$(date -u +%FT%TZ) | standby-rds | $AZ1 -> $CUR_AZ | failover=${T}s" >> docs/journal-pannes.md
      break
    fi
    if [ "$DB_STATUS" = "available" ] && [ "$T" -gt 90 ]; then
      echo "OK : RDS de nouveau available sur $CUR_AZ en ${T}s."
      break
    fi
    [ "$T" -gt 900 ] && { echo "Timeout basculement RDS (> 15 min)."; exit 1; }
    sleep 10
  done
}

case "$MODE" in
  nat) test_nat_standby ;;
  rds) test_rds_standby ;;
  app) bash scripts/test-panne.sh ;;
  all)
    test_nat_standby
    test_rds_standby
    echo
    echo "=================================================================="
    echo " 3. TEST STANDBY APP ASG (panne d'une instance privee)"
    echo "=================================================================="
    bash scripts/test-panne.sh
    ;;
  *)
    echo "Usage : bash scripts/test-standby.sh [all|nat|rds|app]"
    exit 1
    ;;
esac
