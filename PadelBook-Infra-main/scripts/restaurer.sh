#!/usr/bin/env bash
# Demonstration de restauration snapshot RDS :
#   1. Utilise le dernier snapshot manuel padelbook-manuel-* (ou un ID passe en argument, ou --create-now pour en creer un d'abord)
#   2. Restaure vers une base temporaire padelbook-db-restore
#   3. Aligne le mot de passe sur secrets/db.env et interroge les tables metier via Bastion SSH Agent
#   4. Supprime automatiquement la base temporaire en fin de test (via trap)
# Usage : bash scripts/restaurer.sh [snapshot-id | --create-now]
set -euo pipefail
cd "$(dirname "$0")/.."
AWS="$(command -v aws || echo '/c/Program Files/Amazon/AWSCLIV2/aws.exe')"
R="${AWS_REGION:-us-east-1}"
NEW=padelbook-db-restore
ARG="${1:-}"

nettoyer() {
  echo
  echo "== Suppression de la base de test ($NEW) =="
  "$AWS" rds delete-db-instance --db-instance-identifier "$NEW" --skip-final-snapshot --region "$R" >/dev/null 2>&1 || true
  "$AWS" rds wait db-instance-deleted --db-instance-identifier "$NEW" --region "$R" 2>/dev/null || true
  echo "Base temporaire nettoyee."
}
trap nettoyer EXIT

if [ "$ARG" = "--create-now" ]; then
  SNAP="padelbook-manuel-$(date +%Y%m%d-%H%M)"
  echo "Creation immediate du snapshot $SNAP sur padelbook-db..."
  "$AWS" rds create-db-snapshot --db-instance-identifier padelbook-db --db-snapshot-identifier "$SNAP" --region "$R" >/dev/null
  "$AWS" rds wait db-snapshot-available --db-snapshot-identifier "$SNAP" --region "$R"
elif [ -n "$ARG" ]; then
  SNAP="$ARG"
else
  SNAP=$("$AWS" rds describe-db-snapshots --snapshot-type manual --region "$R" \
    --query "sort_by(DBSnapshots[?starts_with(DBSnapshotIdentifier,'padelbook-manuel-')],&SnapshotCreateTime)[-1].DBSnapshotIdentifier" --output text | tr -d '\r')
fi

[ -n "$SNAP" ] && [ "$SNAP" != "None" ] || {
  echo "Aucun snapshot padelbook-manuel-* trouve. Lancez 'bash scripts/restaurer.sh --create-now' ou 'bash scripts/destroy.sh'."
  exit 1
}

SG=$("$AWS" ec2 describe-security-groups --region "$R" --filters "Name=tag:Name,Values=sg-db" \
  --query 'SecurityGroups[0].GroupId' --output text | tr -d '\r')

echo "Snapshot utilise : $SNAP"
START=$(date +%s)
"$AWS" rds restore-db-instance-from-db-snapshot --region "$R" \
  --db-instance-identifier "$NEW" --db-snapshot-identifier "$SNAP" \
  --db-instance-class db.t3.micro --db-subnet-group-name padelbook-db-subnets \
  --vpc-security-group-ids "$SG" --no-publicly-accessible --no-multi-az \
  --tags Key=Projet,Value=padelbook >/dev/null
echo "Restauration en cours (5 a 10 minutes)..."
"$AWS" rds wait db-instance-available --db-instance-identifier "$NEW" --region "$R"
T=$(( $(date +%s) - START ))

ENDPOINT=$("$AWS" rds describe-db-instances --db-instance-identifier "$NEW" --region "$R" \
  --query 'DBInstances[0].Endpoint.Address' --output text | tr -d '\r')
echo "Base restauree en $(( T / 60 )) min $(( T % 60 )) s : $ENDPOINT"

ACCOUNT=$("$AWS" sts get-caller-identity --query Account --output text | tr -d '\r')
BUCKET="padelbook-app-${ACCOUNT}"
PW=$("$AWS" s3 cp "s3://$BUCKET/secrets/db.env" - --region "$R" | tr -d '\r' | grep '^DB_PASSWORD=' | cut -d= -f2-)
"$AWS" rds modify-db-instance --db-instance-identifier "$NEW" --master-user-password "$PW" \
  --apply-immediately --region "$R" >/dev/null
echo "Alignement du mot de passe de la base restauree (1 a 2 minutes)..."
sleep 60
"$AWS" rds wait db-instance-available --db-instance-identifier "$NEW" --region "$R"

echo
echo "== Verification des donnees dans la base restauree =="
bash scripts/sql.sh "SELECT COUNT(*) AS users FROM users; SELECT COUNT(*) AS clubs FROM clubs; SELECT id, court_id, start_at, status, total_price FROM reservations ORDER BY id DESC LIMIT 5;" "$ENDPOINT"

echo "$(date -u +%FT%TZ) | restauration | $SNAP | en ${T} s" >> docs/journal-destructions.md
echo
echo "Astuce : pour reconstruire toute l'infra directement sur ce snapshot :"
echo "  bash scripts/apply.sh --from-snapshot $SNAP --wait"
