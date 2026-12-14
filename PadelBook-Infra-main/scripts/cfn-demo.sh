#!/usr/bin/env bash
# Demonstration AWS CloudFormation (Scenarios 1 & 2) sans conflit avec Terraform.
# Usage :
#   bash scripts/cfn-demo.sh validate   -> valide cloudformation/padelbook.yaml
#   bash scripts/cfn-demo.sh deploy     -> deploie la stack demo-rapide (~35s) et liste les ressources
#   bash scripts/cfn-demo.sh status     -> affiche l etat, les ressources et les sorties
#   bash scripts/cfn-demo.sh destroy    -> supprime la stack CloudFormation et verifie DELETE_COMPLETE
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
STACK_NAME="${CFN_STACK_NAME:-padelbook-cfn-demo}"
TEMPLATE="cloudformation/padelbook.yaml"
ALERT_EMAIL="${ALERT_EMAIL:-contact.baraketchaima@gmail.com}"
CMD="${1:-status}"

"$AWS" sts get-caller-identity >/dev/null || { echo "Identifiants AWS absents ou expires."; exit 1; }

case "$CMD" in
  validate)
    echo "== Validation syntaxique AWS CloudFormation ($TEMPLATE) =="
    "$AWS" cloudformation validate-template \
      --template-body "file://$TEMPLATE" \
      --region "$REGION" \
      --query "{Parameters:Parameters[].ParameterKey,Description:Description}" \
      --output table | tr -d '\r'
    ;;
  deploy)
    MY_IP="${ADMIN_IP:-$(curl -s --max-time 5 https://checkip.amazonaws.com | tr -d '[:space:]' || true)}"
    if [ -z "$MY_IP" ] || ! [[ "$MY_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      MY_IP="127.0.0.1"
    fi
    echo "== Deploiement stack CloudFormation '$STACK_NAME' (mode=demo-rapide, IP=${MY_IP}/32) =="
    START=$(date +%s)
    "$AWS" cloudformation deploy \
      --stack-name "$STACK_NAME" \
      --template-file "$TEMPLATE" \
      --region "$REGION" \
      --parameter-overrides \
        DeployMode=demo-rapide \
        AdminCidr="${MY_IP}/32" \
        AlertEmail="$ALERT_EMAIL"
    END=$(date +%s)
    echo
    echo "Stack '$STACK_NAME' prete en $(( END - START )) s."
    "$AWS" cloudformation describe-stack-resources --stack-name "$STACK_NAME" --region "$REGION" \
      --query "StackResources[].[LogicalResourceId,ResourceType,ResourceStatus]" --output table | tr -d '\r'
    "$AWS" cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" \
      --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" --output table | tr -d '\r'
    ;;
  status)
    echo "== Etat de la stack CloudFormation '$STACK_NAME' =="
    "$AWS" cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" \
      --query "Stacks[0].{StackName:StackName,Status:StackStatus,CreationTime:CreationTime}" --output table | tr -d '\r'
    "$AWS" cloudformation describe-stack-resources --stack-name "$STACK_NAME" --region "$REGION" \
      --query "StackResources[].[LogicalResourceId,ResourceType,ResourceStatus]" --output table | tr -d '\r'
    ;;
  destroy)
    echo "== Suppression de la stack CloudFormation '$STACK_NAME' =="
    START=$(date +%s)
    "$AWS" cloudformation delete-stack --stack-name "$STACK_NAME" --region "$REGION"
    "$AWS" cloudformation wait stack-delete-complete --stack-name "$STACK_NAME" --region "$REGION"
    END=$(date +%s)
    echo "SUCCES : Stack '$STACK_NAME' supprimee en $(( END - START )) s (DELETE_COMPLETE)."
    "$AWS" cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" >/dev/null 2>&1 \
      && echo "ATTENTION : stack encore presente." \
      || echo "Verification OK : 0 ressource CloudFormation restante pour '$STACK_NAME'."
    ;;
  *)
    echo "Usage : bash scripts/cfn-demo.sh validate|deploy|status|destroy"
    exit 1
    ;;
esac
