#!/usr/bin/env bash
# Verification L6 : prouve qu'aucun secret n'est dans Git/historique et verifie la gestion des secrets sur AWS.
# Usage : bash scripts/check-secrets.sh [--aws]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INFRA_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$INFRA_DIR/.." && pwd)"

echo "=================================================================="
echo " Audit Gestion des Secrets & Historique Git (L6)"
echo "=================================================================="

cd "$REPO_ROOT"
echo "1. Fichiers sensibles suivis par Git (hors .example) :"
TRACKED=$(git ls-files | grep -E '(\.env$|\.pem$|\.key$|tfstate|backend\.hcl$|credentials|encryption\.json)' || true)
if [ -z "$TRACKED" ]; then
  echo "   [OK] Aucun fichier sensible suivi dans l'index Git."
else
  echo "   [FAIL] Fichier sensible suivi : $TRACKED"
  exit 1
fi

echo
echo "2. Recherche dans TOUT l'historique Git (commits passes) :"
EXCL=(-- ':(exclude)*check-secrets.sh' ':(exclude)*.md' ':(exclude)*.tex' ':(exclude)*example*' ':(exclude)*test_api*')
HIST_FILES=$(git log --all --name-only --pretty=format: | grep -E '(\.env$|\.pem$|\.key$|tfstate|backend\.hcl$|credentials|encryption\.json)' | sort -u || true)
HIST_AKIA=$(git log --all -S 'AKIA' --oneline "${EXCL[@]}" || true)
HIST_ASIA=$(git log --all -S 'ASIA' --oneline "${EXCL[@]}" || true)
HIST_PEM=$(git log --all -S 'BEGIN RSA PRIVATE KEY' --oneline "${EXCL[@]}" || true)
HIST_OPENSSH=$(git log --all -S 'BEGIN OPENSSH PRIVATE KEY' --oneline "${EXCL[@]}" || true)
HIST_DBPW=$(git log --all -G '(DB_PASSWORD|AWS_SECRET_ACCESS_KEY|SECRET_KEY|JWT_SECRET_KEY)=[A-Za-z0-9/+=!@#%^&*-]{8,}' --oneline "${EXCL[@]}" || true)

if [ -z "${HIST_FILES}${HIST_AKIA}${HIST_ASIA}${HIST_PEM}${HIST_OPENSSH}${HIST_DBPW}" ]; then
  echo "   [OK] Historique Git propre : 0 cle AWS, 0 cle privee, 0 mot de passe, 0 .env/tfstate."
else
  echo "   [FAIL] Elements trouves dans l'historique :"
  printf '%s\n' "$HIST_FILES" "$HIST_AKIA" "$HIST_ASIA" "$HIST_PEM" "$HIST_OPENSSH" "$HIST_DBPW" | sed '/^$/d'
  exit 1
fi

if [ "${1:-}" = "--aws" ]; then
  AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
  REGION="${AWS_REGION:-us-east-1}"
  ACCOUNT=$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')
  BUCKET="padelbook-app-${ACCOUNT}"

  echo
  echo "3. Verification du coffre S3 chiffrement + Block Public Access ($BUCKET) :"
  "$AWS" s3api get-public-access-block --bucket "$BUCKET" --region "$REGION" --output table | tr -d '\r'
  "$AWS" s3api get-bucket-encryption --bucket "$BUCKET" --region "$REGION" --output table | tr -d '\r'

  echo
  echo "4. Verification des permissions /etc/padelbook/db.env sur EC2 privee (via Bastion SSH -A) :"
  bash "$INFRA_DIR/scripts/ssh-app.sh" un "ls -l /etc/padelbook/db.env && sudo grep -E '^(DB_HOST|DB_NAME|DB_USER)=' /etc/padelbook/db.env"
fi
