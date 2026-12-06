#!/usr/bin/env bash
# Test complet d'Auto Scaling par surmenage HTTP :
# Envoie une forte charge continue sur l'API via l'ALB (scripts/charge.py)
# et observe en temps reel la montee CPU, l'alarme CloudWatch, le scale-out 2 -> 3 instances
# et l'arrivee de trafic sur la 3e instance.
# Usage : bash scripts/test-autoscaling.sh [rps] [duree_sec]
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

RPS="${1:-90}"
DUREE="${2:-480}"
AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
PY="$(command -v python3 || command -v python)"

ALB="$(cd infra && terraform output -raw alb_dns_name | tr -d '\r')"
ASG="$(cd infra && terraform output -raw asg_name | tr -d '\r')"
TG=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "AutoScalingGroups[0].TargetGroupARNs[0]" --output text | tr -d '\r')

INIT_DESIRED=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "AutoScalingGroups[0].DesiredCapacity" --output text | tr -d '\r')

echo "=================================================================="
echo " Test de surmenage & Auto Scaling ($ASG)"
echo " ALB : http://$ALB | Charge : ${RPS} req/s pendant ${DUREE}s"
echo " Capacite initiale : $INIT_DESIRED instance(s) | Politique CPU cible : 60 %"
echo "=================================================================="

mkdir -p build
LOG_LOAD="build/autoscaling-load.$$.log"
"$PY" scripts/charge.py "http://$ALB" "$RPS" "$DUREE" 60 > "$LOG_LOAD" 2>&1 &
LOAD_PID=$!

cleanup() {
  kill "$LOAD_PID" >/dev/null 2>&1 || true
  rm -f "$LOG_LOAD"
}
trap cleanup EXIT

START=$(date +%s)
SCALED_OUT=0
echo
echo "Suivi en temps reel (polling toutes les 20s) :"
while kill -0 "$LOAD_PID" 2>/dev/null; do
  T=$(( $(date +%s) - START ))
  DESIRED=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
    --query "AutoScalingGroups[0].DesiredCapacity" --output text | tr -d '\r')
  INSERVICE=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
    --query "length(AutoScalingGroups[0].Instances[?LifecycleState=='InService'])" --output text | tr -d '\r')
  HEALTHY=$("$AWS" elbv2 describe-target-health --target-group-arn "$TG" --region "$REGION" \
    --query "length(TargetHealthDescriptions[?TargetHealth.State=='healthy'])" --output text | tr -d '\r')
  ALARM=$("$AWS" cloudwatch describe-alarms --alarm-names "padelbook-cpu-eleve" --region "$REGION" \
    --query "MetricAlarms[0].StateValue" --output text 2>/dev/null | tr -d '\r' || echo "?")

  END_ISO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  START_ISO=$(date -u -d '3 minutes ago' +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || "$PY" -c "import datetime;print((datetime.datetime.utcnow()-datetime.timedelta(minutes=3)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
  CPU=$("$AWS" cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization \
    --dimensions "Name=AutoScalingGroupName,Values=$ASG" --start-time "$START_ISO" --end-time "$END_ISO" \
    --period 60 --statistics Average --region "$REGION" \
    --query "sort_by(Datapoints,&Timestamp)[-1].Average" --output text 2>/dev/null | tr -d '\r' || echo "None")
  [ "$CPU" = "None" ] || [ -z "$CPU" ] && CPU="en attente" || CPU="$(printf '%.1f%%' "$CPU")"

  echo "  [${T}s] CPU=${CPU} | Alarme=${ALARM} | ASG Desired=${DESIRED} InService=${INSERVICE} | ALB Healthy=${HEALTHY}"

  if [ "${HEALTHY:-0}" -ge 3 ] || { [ "${DESIRED:-0}" -ge 3 ] && [ "${INSERVICE:-0}" -ge 3 ]; }; then
    SCALED_OUT=1
    echo
    echo "SUCCESS : Scale-out detecte ! L'ASG est passe a $DESIRED instances ($HEALTHY cibles saines dans l'ALB)."
    echo "$(date -u +%FT%TZ) | autoscaling | $ASG 2->${DESIRED} sous ${RPS} req/s en ${T}s" >> docs/journal-pannes.md
    break
  fi
  sleep 20
done

wait "$LOAD_PID" || true
echo
echo "== Resume de la charge HTTP envoyee =="
tail -n 12 "$LOG_LOAD" || true

if [ "$SCALED_OUT" = "1" ]; then
  echo
  echo "Verifier la repartition sur les 3 instances :"
  bash scripts/verifier.sh | grep -A 12 "Repartition" || true
else
  echo
  echo "INFO : La capacite souhaitee est actuellement $DESIRED (cibles saines : $HEALTHY)."
  echo "Note : CloudWatch met 2 a 4 minutes pour evaluer TargetTracking ; relancez avec une duree >= 480s ou plus de RPS."
fi
