#!/usr/bin/env bash
# Demonstration EN DIRECT des alarmes CloudWatch (L6).
# Usage :
#   bash scripts/demo-alarme.sh nginx   -> arrete Nginx sur 1 EC2 et suit 'padelbook-cibles-non-saines' -> ALARM
#   bash scripts/demo-alarme.sh cpu     -> charge le CPU des EC2 et suit 'padelbook-cpu-eleve' -> ALARM
#   bash scripts/demo-alarme.sh status  -> affiche l'etat instantane des 5 alarmes CloudWatch
#   bash scripts/demo-alarme.sh reset   -> retablit Nginx et arrete la charge CPU
set -euo pipefail
cd "$(dirname "$0")/.."

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

show_status() {
  "$AWS" cloudwatch describe-alarms --alarm-name-prefix "padelbook-" --region "$REGION" \
    --query "MetricAlarms[].[AlarmName,StateValue,MetricName,Threshold]" --output table | tr -d '\r'
}

watch_alarm() {
  local NAME="$1"
  local MAX_SEC="${2:-300}"
  local START
  START=$(date +%s)
  echo
  echo "Suivi en direct de l'alarme '$NAME' (Ctrl+C pour quitter) :"
  while true; do
    local T=$(( $(date +%s) - START ))
    local STATE REASON
    STATE=$("$AWS" cloudwatch describe-alarms --alarm-names "$NAME" --region "$REGION" \
      --query "MetricAlarms[0].StateValue" --output text | tr -d '\r')
    REASON=$("$AWS" cloudwatch describe-alarms --alarm-names "$NAME" --region "$REGION" \
      --query "MetricAlarms[0].StateReason" --output text | tr -d '\r')
    echo "  [${T}s] $NAME = $STATE"
    if [ "$STATE" = "ALARM" ]; then
      echo
      echo "SUCCES : L'alarme '$NAME' est passee en ALARM en ${T}s !"
      echo "Raison AWS : $REASON"
      break
    fi
    [ "$T" -ge "$MAX_SEC" ] && { echo "Delai atteint (${MAX_SEC}s) ; verifiez dans la console CloudWatch."; break; }
    sleep 15
  done
}

case "${1:-status}" in
  nginx)
    ALB=$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')
    echo "== Declenchement Alarme 1 : padelbook-cibles-non-saines =="
    bash scripts/ssh-app.sh un "sudo systemctl stop nginx"
    echo "Nginx arrete sur 1 serveur prive. Verification que le site reste en ligne via le 2e serveur :"
    echo "  HTTP /health = $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://$ALB/health")"
    watch_alarm "padelbook-cibles-non-saines" 240
    ;;
  cpu)
    echo "== Declenchement Alarme 2 : padelbook-cpu-eleve (CPU > 70% pendant 2 min) =="
    bash scripts/ssh-app.sh tous "for i in 1 2; do nohup timeout 360 yes >/dev/null 2>&1 & done; sleep 1"
    echo "Charge CPU 100 % lancee sur les serveurs App."
    watch_alarm "padelbook-cpu-eleve" 360
    ;;
  status)
    echo "== Etat actuel des alarmes CloudWatch PadelBook =="
    show_status
    ;;
  reset)
    echo "== Retablissement apres demonstration =="
    bash scripts/ssh-app.sh tous "pkill -f '^yes$' || true; sudo systemctl start nginx || true"
    show_status
    ;;
  *)
    echo "Usage : bash scripts/demo-alarme.sh nginx|cpu|status|reset"
    exit 1
    ;;
esac
