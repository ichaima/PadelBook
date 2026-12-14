#!/usr/bin/env bash
# Test de panne : supprime UNE instance et mesure le temps de remplacement (objectif < 8 minutes).
# Le temps s'arrete quand l'ALB voit de nouveau 2 cibles SAINES (healthy) en plus de l'instance supprimee.
# Pendant ce temps, on interroge le site : il doit continuer a repondre 200.
set -uo pipefail
cd "$(dirname "$0")/../infra"

ALB=$(terraform output -raw alb_dns_name)
ASG=$(terraform output -raw asg_name)
TG=$(aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region us-east-1 \
  --query "AutoScalingGroups[0].TargetGroupARNs[0]" --output text)

ID=$(aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region us-east-1 \
  --query "AutoScalingGroups[0].Instances[?LifecycleState=='InService'].InstanceId | [0]" --output text)
[ -n "$ID" ] && [ "$ID" != "None" ] || { echo "Aucune instance en service : lancez apply.sh puis verifier.sh."; exit 1; }

echo "Instance supprimee : $ID"
START=$(date +%s)
aws ec2 terminate-instances --instance-ids "$ID" --region us-east-1 >/dev/null

while true; do
  T=$(( $(date +%s) - START ))
  CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 "http://$ALB/health")
  N=$(aws elbv2 describe-target-health --target-group-arn "$TG" --region us-east-1 \
    --query "length(TargetHealthDescriptions[?TargetHealth.State=='healthy' && Target.Id!='$ID'])" --output text)
  echo "  ${T}s   site : HTTP $CODE   cibles saines (sans la supprimee) : $N / 2"
  if [ "$N" -ge 2 ]; then
    echo
    echo "Remplacement termine en $(( T / 60 )) min $(( T % 60 )) s (objectif : moins de 8 min)."
    echo "$(date -u +%FT%TZ) | panne | instance $ID | remplacee en ${T} s" >> ../docs/journal-pannes.md
    SNS_ARN=$(terraform output -raw sns_topic_arn 2>/dev/null | tr -d '\r' || true)
    [ -n "$SNS_ARN" ] && echo "Notifications e-mail ASG (TERMINATE/LAUNCH) envoyees sur SNS : $SNS_ARN"
    break
  fi
  [ "$T" -gt 900 ] && { echo "Plus de 15 minutes : voir le guide."; exit 1; }
  sleep 10
done
