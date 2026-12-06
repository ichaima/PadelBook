#!/usr/bin/env bash
# Reconstruit TOUTE l'infrastructure + publie l'application en UNE SEULE COMMANDE.
# Options :
#   --wait                 attend que l'ALB reponde 200 et lance verifier.sh + test-api.sh
#   --from-snapshot <id>   restaure la base RDS depuis un snapshot manuel existant (et aligne le mot de passe)
#   --single-az            desactive Multi-AZ sur RDS (economie max ; par defaut Multi-AZ Standby actif)
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

WAIT_HEALTH=0
SNAPSHOT_ID="${DB_SNAPSHOT:-}"
MULTI_AZ="true"

while [ $# -gt 0 ]; do
  case "$1" in
    --wait) WAIT_HEALTH=1; shift ;;
    --from-snapshot) SNAPSHOT_ID="${2:?Identifiant snapshot manquant}"; shift 2 ;;
    --single-az) MULTI_AZ="false"; shift ;;
    *) echo "Option inconnue : $1"; exit 1 ;;
  esac
done

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

# 1. Verification de la session AWS Academy Learner Lab
"$AWS" sts get-caller-identity >/dev/null || {
  echo "Identifiants AWS absents ou expires."
  echo "Copiez vos credentials AWS Academy Learner Lab dans ~/.aws/credentials puis relancez."
  exit 1
}

# 2. Bootstrap automatique du bucket d'etat Terraform si absent
if [ ! -f "infra/backend.hcl" ]; then
  echo "== Initialisation automatique du backend S3 Terraform =="
  bash scripts/bootstrap-state.sh
fi

# 3. Detection automatique de votre IP publique pour l'acces SSH Bastion (/32)
MY_IP="${ADMIN_IP:-$(curl -s --max-time 5 https://checkip.amazonaws.com | tr -d '[:space:]' || true)}"
TF_IP_ARGS=()
if [ -n "$MY_IP" ] && [[ "$MY_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "IP publique detectee pour SSH Bastion : ${MY_IP}/32"
  TF_IP_ARGS=(-var="admin_cidrs=[\"${MY_IP}/32\"]")
else
  echo "Detection IP impossible : utilisation de admin_cidrs dans infra/env/dev.tfvars."
fi

TF_SNAP_ARGS=(-var="db_multi_az=${MULTI_AZ}")
if [ -n "$SNAPSHOT_ID" ]; then
  echo "Restauration RDS demandee depuis le snapshot : $SNAPSHOT_ID"
  TF_SNAP_ARGS+=(-var="db_snapshot_identifier=${SNAPSHOT_ID}")
fi

START=$(date +%s)
cd "$ROOT_DIR/infra"
terraform init -input=false -reconfigure -backend-config=backend.hcl

# 4. Creer le bucket S3 applicatif et publier l'archive AVANT de lancer les ASG
echo "== Etape 1/2 : Stockage S3 & publication de l'archive applicative =="
terraform apply -input=false -auto-approve -target=module.stockage -var-file=env/dev.tfvars "${TF_IP_ARGS[@]}"

cd "$ROOT_DIR"
bash scripts/build-archive.sh

echo "== Etape 2/2 : Construction complete (VPC, VPCE S3, Bastion SSH -A, ASG NAT, ALB, RDS Multi-AZ=$MULTI_AZ, ASG App, CloudWatch) =="
cd "$ROOT_DIR/infra"
terraform apply -input=false -auto-approve -var-file=env/dev.tfvars "${TF_IP_ARGS[@]}" "${TF_SNAP_ARGS[@]}"

# Lors d'une restauration snapshot, aligner le mot de passe RDS restaure sur secrets/db.env
if [ -n "$SNAPSHOT_ID" ]; then
  BUCKET="$(terraform output -raw bucket_name | tr -d '\r')"
  PW=$("$AWS" s3 cp "s3://$BUCKET/secrets/db.env" - --region "$REGION" | tr -d '\r' | grep '^DB_PASSWORD=' | cut -d= -f2-)
  echo "== Alignement du mot de passe RDS restaure avec secrets/db.env =="
  "$AWS" rds modify-db-instance --db-instance-identifier padelbook-db --master-user-password "$PW" --apply-immediately --region "$REGION" >/dev/null
  sleep 15
  "$AWS" rds wait db-instance-available --db-instance-identifier padelbook-db --region "$REGION"
fi

END=$(date +%s)

ALB_DNS="$(terraform output -raw alb_dns_name | tr -d '\r')"
BASTION_IP="$(terraform output -raw bastion_public_ip | tr -d '\r')"
echo
echo "Infrastructure et application pretes en $(( (END-START)/60 )) min $(( (END-START)%60 )) s."
echo "$(date -u +%FT%TZ) | apply | $(( END-START )) s | multi_az=$MULTI_AZ | snap=${SNAPSHOT_ID:-none}" >> ../docs/journal-destructions.md
echo
echo "Site PadelBook (ALB)  : http://${ALB_DNS}"
echo "Bastion public (-A)   : ec2-user@${BASTION_IP}  (bash scripts/ssh-bastion.sh)"
echo "Dashboard CloudWatch  : padelbook"

if [ "$WAIT_HEALTH" = "1" ]; then
  cd "$ROOT_DIR"
  bash scripts/verifier.sh
  bash scripts/test-api.sh
else
  echo "Les instances finalisent le boot (2 a 4 min). Lancez ensuite :"
  echo "  bash scripts/verifier.sh && bash scripts/test-api.sh"
fi
