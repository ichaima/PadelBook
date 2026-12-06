#!/usr/bin/env bash
set -euo pipefail
AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
if [ ! -x "$AWS" ] && ! command -v "$AWS" >/dev/null 2>&1; then
  echo "AWS CLI introuvable. Installez AWS CLI v2 puis relancez Git Bash."
  exit 1
fi

REGION="us-east-1"
ACCOUNT_ID="$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')"
BUCKET="padelbook-tfstate-${ACCOUNT_ID}"

if "$AWS" s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  echo "Le bucket $BUCKET existe deja : on verifie ses protections."
else
  "$AWS" s3api create-bucket --bucket "$BUCKET" --region "$REGION"
  echo "Bucket $BUCKET cree."
fi

"$AWS" s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled
"$AWS" s3api put-public-access-block --bucket "$BUCKET" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
"$AWS" s3api put-bucket-encryption --bucket "$BUCKET" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
"$AWS" s3api put-bucket-tagging --bucket "$BUCKET" \
  --tagging 'TagSet=[{Key=Projet,Value=padelbook},{Key=Usage,Value=etat-terraform}]'

cat > "$(dirname "$0")/../infra/backend.hcl" <<EOF
bucket       = "$BUCKET"
key          = "padelbook/dev/terraform.tfstate"
region       = "$REGION"
use_lockfile = true
EOF
echo "infra/backend.hcl ecrit (il n'est pas commite). Prochaine etape : bash scripts/apply.sh"