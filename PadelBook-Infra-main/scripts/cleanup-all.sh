#!/usr/bin/env bash
# Nettoyage TOTAL en fin de projet : detruit l'infra, les snapshots manuels et les buckets S3.
# ATTENTION : action irreversible (perte de l'etat Terraform et des sauvegardes).
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
REGION="${AWS_REGION:-us-east-1}"

"$AWS" sts get-caller-identity >/dev/null || { echo "Identifiants AWS absents ou expires."; exit 1; }
ACCOUNT=$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')

if [ "${1:-}" != "--yes" ]; then
  echo "Ce script va supprimer :"
  echo "  - Toute l'infra Terraform (si active)"
  echo "  - Tous les snapshots RDS padelbook-manuel-*"
  echo "  - Les buckets S3 padelbook-app-$ACCOUNT et padelbook-tfstate-$ACCOUNT"
  read -r -p "Confirmer la suppression totale ? (oui/non) : " ANS
  [ "$ANS" = "oui" ] || { echo "Annule."; exit 0; }
fi

if [ -f "infra/backend.hcl" ]; then
  bash scripts/destroy.sh --no-snapshot || true
fi

for SNAP in $("$AWS" rds describe-db-snapshots --snapshot-type manual --region "$REGION" \
  --query "DBSnapshots[?starts_with(DBSnapshotIdentifier,'padelbook-manuel-')].DBSnapshotIdentifier" --output text | tr -d '\r'); do
  echo "Suppression du snapshot $SNAP..."
  "$AWS" rds delete-db-snapshot --db-snapshot-identifier "$SNAP" --region "$REGION" >/dev/null || true
done

for B in "padelbook-app-${ACCOUNT}" "padelbook-tfstate-${ACCOUNT}"; do
  if "$AWS" s3api head-bucket --bucket "$B" --region "$REGION" 2>/dev/null; then
    echo "Vidage et suppression du bucket s3://$B..."
    "$AWS" s3 rm "s3://$B" --recursive --region "$REGION" >/dev/null || true
    # Supprime aussi les versions d'objets (buckets versionnes)
    "$AWS" s3api list-object-versions --bucket "$B" --region "$REGION" \
      --query 'Versions[].{Key:Key,VersionId:VersionId}' --output text | tr -d '\r' | \
      while read -r KEY VID; do
        [ -n "${KEY:-}" ] && [ "$KEY" != "None" ] && "$AWS" s3api delete-object --bucket "$B" --key "$KEY" --version-id "$VID" --region "$REGION" >/dev/null || true
      done
    "$AWS" s3api list-object-versions --bucket "$B" --region "$REGION" \
      --query 'DeleteMarkers[].{Key:Key,VersionId:VersionId}' --output text | tr -d '\r' | \
      while read -r KEY VID; do
        [ -n "${KEY:-}" ] && [ "$KEY" != "None" ] && "$AWS" s3api delete-object --bucket "$B" --key "$KEY" --version-id "$VID" --region "$REGION" >/dev/null || true
      done
    "$AWS" s3api delete-bucket --bucket "$B" --region "$REGION" >/dev/null || true
  fi
done

rm -f infra/backend.hcl
echo "Nettoyage total termine."
