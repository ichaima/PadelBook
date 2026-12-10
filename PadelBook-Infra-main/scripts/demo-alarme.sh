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
PY="$(command -v python3 || command -v python)"

show_status() {
  "$AWS" cloudwatch describe-alarms --alarm-name-prefix "padelbook-" --region "$REGION" \
    --query "MetricAlarms[].[AlarmName,StateValue,MetricName,Threshold]" --output table | tr -d '\r'
}

watch_alarm() {
  local NAME="$1"
  local MAX_SEC="${2:-420}"
  local SHOW_CPU="${3:-0}"
  local START ASG
  START=$(date +%s)
  ASG=$(cd infra && terraform output -raw asg_name | tr -d '\r')
  echo
  echo "Suivi en direct de l'alarme '$NAME' (Ctrl+C pour quitter) :"
  while true; do
    local T=$(( $(date +%s) - START ))
    local STATE REASON EXTRA=""
    STATE=$("$AWS" cloudwatch describe-alarms --alarm-names "$NAME" --region "$REGION" \
      --query "MetricAlarms[0].StateValue" --output text | tr -d '\r')
    REASON=$("$AWS" cloudwatch describe-alarms --alarm-names "$NAME" --region "$REGION" \
      --query "MetricAlarms[0].StateReason" --output text | tr -d '\r')
    if [ "$SHOW_CPU" = "1" ]; then
      local END_ISO START_ISO CPU
      END_ISO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
      START_ISO=$("$PY" -c "import datetime;print((datetime.datetime.utcnow()-datetime.timedelta(minutes=3)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
      CPU=$("$AWS" cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization \
        --dimensions "Name=AutoScalingGroupName,Values=$ASG" --start-time "$START_ISO" --end-time "$END_ISO" \
        --period 60 --statistics Average --region "$REGION" \
        --query "sort_by(Datapoints,&Timestamp)[-1].Average" --output text 2>/dev/null | tr -d '\r' || echo "None")
      [ "$CPU" = "None" ] || [ -z "$CPU" ] && EXTRA=" | CPU=en_attente" || EXTRA=" | CPU=$(printf '%.1f%%' "$CPU")"
    fi
    echo "  [${T}s] $NAME = $STATE${EXTRA}"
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
    echo "Nginx arrete sur 1 serveur prive. Attente 35s (2 healthchecks ALB) puis verification continuite :"
    sleep 35
    echo "  HTTP /health (via le 2e serveur sain) = $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://$ALB/health")"
    watch_alarm "padelbook-cibles-non-saines" 240 0
    ;;
  cpu)
    echo "== Declenchement Alarme 2 : padelbook-cpu-eleve (CPU > 70% pendant 2 min) =="
    bash scripts/ssh-app.sh tous "nohup bash -c 'for i in \$(seq 1 \$(nproc)); do timeout 420 yes >/dev/null 2>&1 & done; wait' >/dev/null 2>&1 </dev/null &"
    echo "Charge CPU 100 % lancee sur tous les vCPU des serveurs App."
    watch_alarm "padelbook-cpu-eleve" 420 1
    ;;
  status)
    echo "== Etat actuel des alarmes CloudWatch PadelBook =="
    show_status
    ;;
  reset)
    echo "== Retablissement apres demonstration =="
    bash scripts/ssh-app.sh tous "pkill -f '^yes$' || true; pkill -f 'timeout 420 yes' || true; sudo systemctl start nginx || true"
    show_status
    ;;
  *)
    echo "Usage : bash scripts/demo-alarme.sh nginx|cpu|status|reset"
    exit 1
    ;;
esac
