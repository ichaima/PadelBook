#!/usr/bin/env bash
# Scenario 4 (BDD) : Simule une panne RDS -> alarme CloudWatch -> notification e-mail SNS -> restauration.
# Usage :
#   bash scripts/test-panne-bdd.sh panne      -> bloque temporairement sg-db:3306, declenche alarme 5xx + e-mail SNS, puis retablit (rapide ~90s)
#   bash scripts/test-panne-bdd.sh failover   -> declenche bascule RDS Multi-AZ --force-failover + evenement SNS RDS
#   bash scripts/test-panne-bdd.sh restore    -> lance la restauration RDS depuis le dernier snapshot manuel
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
MODE="${1:-panne}"

ALB="$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')"
SNS_ARN="$(cd infra && terraform output -raw sns_topic_arn 2>/dev/null | tr -d '\r' || true)"

check_sns() {
  if [ -n "$SNS_ARN" ]; then
    echo "== Verification abonnement e-mail SNS ($SNS_ARN) =="
    "$AWS" sns list-subscriptions-by-topic --topic-arn "$SNS_ARN" --region "$REGION" \
      --query "Subscriptions[].[Protocol,Endpoint,SubscriptionArn]" --output table | tr -d '\r'
  fi
}

case "$MODE" in
  panne)
    check_sns
    SG_DB=$("$AWS" ec2 describe-security-groups --region "$REGION" --filters "Name=tag:Name,Values=sg-db" \
      --query 'SecurityGroups[0].GroupId' --output text | tr -d '\r')
    SG_APP=$("$AWS" ec2 describe-security-groups --region "$REGION" --filters "Name=tag:Name,Values=sg-app" \
      --query 'SecurityGroups[0].GroupId' --output text | tr -d '\r')
    [ -n "$SG_DB" ] && [ "$SG_DB" != "None" ] || { echo "sg-db introuvable."; exit 1; }
    [ -n "$SG_APP" ] && [ "$SG_APP" != "None" ] || { echo "sg-app introuvable."; exit 1; }

    retablir_sg() {
      "$AWS" ec2 authorize-security-group-ingress --group-id "$SG_DB" \
        --ip-permissions "[{\"IpProtocol\":\"tcp\",\"FromPort\":3306,\"ToPort\":3306,\"UserIdGroupPairs\":[{\"GroupId\":\"$SG_APP\",\"Description\":\"MySQL 3306 depuis les serveurs App uniquement\"}]}]" \
        --region "$REGION" >/dev/null 2>&1 || true
    }
    trap retablir_sg EXIT

    echo
    echo "== 1. Simulation de panne BDD (coupure flux MySQL 3306 sur $SG_DB) =="
    "$AWS" ec2 revoke-security-group-ingress --group-id "$SG_DB" --protocol tcp --port 3306 \
      --source-group "$SG_APP" --region "$REGION" >/dev/null
    echo "Regle 3306 retiree : la base RDS est isolee des serveurs App."

    echo
    echo "== 2. Requetes API vers /api/auth/login (provoque HTTP 500 -> metrique 5xx CloudWatch) =="
    for i in 1 2 3; do
      CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 20 -X POST -H "Content-Type: application/json" \
        -d '{"email":"joueur@padelbook.tn","password":"Joueur1234"}' "http://$ALB/api/auth/login" || echo 504)
      echo "  Requete $i -> HTTP $CODE (erreur attendue pendant panne BDD)"
    done

    echo
    echo "== 3. Attente du passage en ALARM de 'padelbook-erreurs-5xx' (envoi e-mail SNS) =="
    START=$(date +%s)
    while true; do
      T=$(( $(date +%s) - START ))
      STATE=$("$AWS" cloudwatch describe-alarms --alarm-names "padelbook-erreurs-5xx" --region "$REGION" \
        --query "MetricAlarms[0].StateValue" --output text | tr -d '\r')
      echo "  [${T}s] padelbook-erreurs-5xx = $STATE"
      if [ "$STATE" = "ALARM" ]; then
        echo "SUCCES : Alarme 'padelbook-erreurs-5xx' passee en ALARM en ${T}s -> notification e-mail SNS envoyee !"
        break
      fi
      [ "$T" -ge 180 ] && { echo "Delai 180s atteint ; verifiez l'onglet Alarmes dans CloudWatch."; break; }
      sleep 15
    done

    echo
    echo "== 4. Retablissement de la connectivite BDD ($SG_DB :3306 <- $SG_APP) =="
    retablir_sg
    trap - EXIT
    sleep 3
    CODE_OK=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 -X POST -H "Content-Type: application/json" \
      -d '{"email":"joueur@padelbook.tn","password":"Joueur1234"}' "http://$ALB/api/auth/login")
    echo "  Verification apres retablissement : POST /api/auth/login -> HTTP $CODE_OK"
    echo "$(date -u +%FT%TZ) | panne-bdd | alarme 5xx + SNS + retablissement HTTP $CODE_OK" >> docs/journal-pannes.md
    echo
    echo "Astuce : pour demontrer la restauration complete d'un snapshot RDS :"
    echo "  bash scripts/restaurer.sh --create-now"
    ;;
  failover)
    check_sns
    bash scripts/test-standby.sh rds
    echo "Verifiez la reception de l'evenement RDS par e-mail via SNS ($SNS_ARN)."
    ;;
  restore)
    check_sns
    bash scripts/restaurer.sh --create-now
    ;;
  *)
    echo "Usage : bash scripts/test-panne-bdd.sh panne|failover|restore"
    exit 1
    ;;
esac
