#!/usr/bin/env bash
# Empaquete PadelBook-Backend/backend (api/) et PadelBook-Frontend (web/) dans une archive tar.gz
# et la publie dans S3 (releases/<archive> + releases/current).
# Option : --dry-run pour generer l'archive localement sans appel AWS.
set -euo pipefail
cd "$(dirname "$0")/.."

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN=1
fi

BACKEND_DIR="../PadelBook-Backend/backend"
FRONTEND_DIR="../PadelBook-Frontend"

[ -d "$BACKEND_DIR/app" ] || { echo "Erreur : dossier backend introuvable ($BACKEND_DIR)."; exit 1; }
[ -f "$FRONTEND_DIR/index.html" ] || { echo "Erreur : dossier frontend introuvable ($FRONTEND_DIR)."; exit 1; }

STAMP="$(date -u +%Y%m%d-%H%M%S)"
ARCHIVE="padelbook-${STAMP}.tar.gz"
STAGE="build/stage-${STAMP}"

rm -rf "$STAGE"
mkdir -p "$STAGE/api" "$STAGE/web" build

# Copie propre du backend (sans venv, cache, .env local, ni base SQLite locale)
tar -C "$BACKEND_DIR" \
  --exclude='.venv' \
  --exclude='venv' \
  --exclude='__pycache__' \
  --exclude='.pytest_cache' \
  --exclude='instance' \
  --exclude='.env' \
  --exclude='*.pyc' \
  --exclude='*.db' \
  -cf - . | tar -C "$STAGE/api" -xf -

# Copie propre du frontend
tar -C "$FRONTEND_DIR" \
  --exclude='.vscode' \
  --exclude='.git' \
  -cf - . | tar -C "$STAGE/web" -xf -

tar -C "$STAGE" -czf "build/$ARCHIVE" api web
rm -rf "$STAGE"

SIZE=$(du -h "build/$ARCHIVE" | awk '{print $1}')
echo "Archive prete : build/$ARCHIVE ($SIZE)"

if [ "$DRY_RUN" = "1" ]; then
  echo "Mode --dry-run : aucun envoi vers S3."
  exit 0
fi

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"
ACCOUNT_ID="$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')"
BUCKET="padelbook-app-${ACCOUNT_ID}"

"$AWS" s3api head-bucket --bucket "$BUCKET" --region "$REGION" >/dev/null 2>&1 || {
  echo "Bucket S3 $BUCKET introuvable : lancez d'abord terraform apply -target=module.stockage."
  exit 1
}

"$AWS" s3 cp "build/$ARCHIVE" "s3://$BUCKET/releases/$ARCHIVE" --region "$REGION"
printf "%s\n" "$ARCHIVE" | "$AWS" s3 cp - "s3://$BUCKET/releases/current" --region "$REGION"
echo "Archive publiee : s3://$BUCKET/releases/$ARCHIVE (current mis a jour)."
