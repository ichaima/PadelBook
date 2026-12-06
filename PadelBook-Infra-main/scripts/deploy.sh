#!/usr/bin/env bash
# Deploie une nouvelle version : archive dans S3, puis remplacement PROGRESSIF des serveurs
# (un serveur a la fois : le site reste disponible pendant tout le deploiement).
# Remarque : le Learner Lab interdit autoscaling:StartInstanceRefresh (politique SCP).
set -euo pipefail
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
cd "$(dirname "$0")/.."

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

"$AWS" sts get-caller-identity >/dev/null || { echo "Identifiants AWS absents ou expires."; exit 1; }

ASG="$(cd infra && terraform output -raw asg_name 2>/dev/null | tr -d '\r' || true)"
ASG="${ASG:-padelbook-asg}"

ASG_EXISTS=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "length(AutoScalingGroups)" --output text 2>/dev/null | tr -d '\r' || echo 0)

if [ "${ASG_EXISTS:-0}" = "0" ]; then
  echo "Erreur : Auto Scaling Group '$ASG' introuvable dans $REGION."
  echo "Auto Scaling Groups detectes dans votre compte :"
  "$AWS" autoscaling describe-auto-scaling-groups --region "$REGION" \
    --query "AutoScalingGroups[].[AutoScalingGroupName,DesiredCapacity,length(Instances)]" --output table || true
  echo "Si l'infrastructure est detruite, lancez : bash scripts/apply.sh --wait"
  exit 1
fi

bash scripts/build-archive.sh

TG=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "AutoScalingGroups[0].TargetGroupARNs[0]" --output text | tr -d '\r')
DESIRED=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "AutoScalingGroups[0].DesiredCapacity" --output text | tr -d '\r')
TARGET_MIN="${DESIRED:-2}"
[ "$TARGET_MIN" -lt 1 ] && TARGET_MIN=1

ANCIENS=$("$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
  --query "AutoScalingGroups[0].Instances[?LifecycleState=='InService'].InstanceId" --output text | tr -d '\r')

if [ -z "$ANCIENS" ] || [ "$ANCIENS" = "None" ]; then
  echo "Aucune instance 'InService' pour l'instant dans $ASG (nouvelles instances en demarrage ?)."
  "$AWS" autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --region "$REGION" \
    --query "AutoScalingGroups[0].Instances[].[InstanceId,LifecycleState,HealthStatus]" --output table
  echo "L'archive vient d'etre publiee dans S3 : les instances en cours de boot installeront automatiquement la nouvelle version."
  exit 0
fi

START=$(date +%s)
REPLACED=0
for ID in $ANCIENS; do
  [ -n "$ID" ] && [ "$ID" != "None" ] || continue
  echo
  echo "Remplacement du serveur $ID ..."
  "$AWS" ec2 terminate-instances --instance-ids "$ID" --region "$REGION" >/dev/null
  REPLACED=$((REPLACED + 1))
  while true; do
    T=$(( $(date +%s) - START ))
    N=$("$AWS" elbv2 describe-target-health --target-group-arn "$TG" --region "$REGION" \
      --query "length(TargetHealthDescriptions[?TargetHealth.State=='healthy' && Target.Id!='$ID'])" --output text | tr -d '\r')
    echo "  ${T}s   serveurs sains (sans $ID) : $N / $TARGET_MIN"
    [ "${N:-0}" -ge "$TARGET_MIN" ] && break
    [ "$T" -gt 1800 ] && { echo "Plus de 30 minutes : voir la console EC2 et l'ALB."; exit 1; }
    sleep 15
  done
done

T=$(( $(date +%s) - START ))
echo
echo "Deploiement termine en $(( T / 60 )) min $(( T % 60 )) s ($REPLACED serveur(s) remplace(s), un a la fois)."
echo "$(date -u +%FT%TZ) | deploy | $T s | $REPLACED instances" >> docs/journal-destructions.md
