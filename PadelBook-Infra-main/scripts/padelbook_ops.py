#!/usr/bin/env python3
"""Outil d'exploitation AWS PadelBook avec Boto3 (Bonus 9.1).

Integre au cycle de vie PadelBook pour :
  1. audit        : verifier la conformite securite/reseau/chiffrement/tags de toute l'infra
  2. cost-report  : calculer le cout horaire reel des ressources actives et l'autonomie sur 50 $
  3. cleanup-idle : detecter/nettoyer les volumes EBS orphelins, bases de test et vieux snapshots

Usage :
  python scripts/padelbook_ops.py audit
  python scripts/padelbook_ops.py cost-report
  python scripts/padelbook_ops.py cleanup-idle [--apply] [--keep-snapshots 2]
"""
import argparse
import sys
from datetime import datetime, timezone

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    print("Module boto3 absent. Installez-le avec : pip install -r scripts/requirements.txt")
    sys.exit(2)

REGION = "us-east-1"
REQUIRED_TAGS = {"Projet", "Groupe", "Environnement", "Responsable"}


def session_clients(region=REGION):
    sess = boto3.Session(region_name=region)
    return {
        "sts": sess.client("sts"),
        "ec2": sess.client("ec2"),
        "elbv2": sess.client("elbv2"),
        "autoscaling": sess.client("autoscaling"),
        "rds": sess.client("rds"),
        "s3": sess.client("s3"),
        "cw": sess.client("cloudwatch"),
        "logs": sess.client("logs"),
        "sns": sess.client("sns"),
    }


def run_audit(c):
    ok_count = 0
    warn_count = 0
    fail_count = 0

    def check(label, passed, detail="", warn=False):
        nonlocal ok_count, warn_count, fail_count
        if passed:
            print(f"  [OK]   {label}" + (f" ({detail})" if detail else ""))
            ok_count += 1
        elif warn:
            print(f"  [WARN] {label}" + (f" ({detail})" if detail else ""))
            warn_count += 1
        else:
            print(f"  [FAIL] {label}" + (f" ({detail})" if detail else ""))
            fail_count += 1

    account = c["sts"].get_caller_identity()["Account"]
    print(f"== Audit de conformite PadelBook (compte {account}, region {REGION}) ==")

    # 1. Instances EC2 (IMDSv2, EBS chiffre, tags)
    res = c["ec2"].describe_instances(
        Filters=[
            {"Name": "tag:Projet", "Values": ["padelbook"]},
            {"Name": "instance-state-name", "Values": ["pending", "running"]},
        ]
    )
    instances = [i for r in res["Reservations"] for i in r["Instances"]]
    check("Instances EC2 actives trouvees", len(instances) >= 4, f"{len(instances)} instances (App + NAT + Bastion)")

    vol_ids = []
    for inst in instances:
        iid = inst["InstanceId"]
        name = next((t["Value"] for t in inst.get("Tags", []) if t["Key"] == "Name"), iid)
        imdsv2 = inst.get("MetadataOptions", {}).get("HttpTokens") == "required"
        tags_present = {t["Key"] for t in inst.get("Tags", [])}
        missing_tags = REQUIRED_TAGS - tags_present
        check(f"IMDSv2 obligatoire sur {name} ({iid})", imdsv2)
        check(f"Tags requis sur {name} ({iid})", not missing_tags, f"manquants={sorted(missing_tags)}" if missing_tags else "complets", warn=True)
        for bdm in inst.get("BlockDeviceMappings", []):
            vid = bdm.get("Ebs", {}).get("VolumeId")
            if vid:
                vol_ids.append(vid)

    if vol_ids:
        vols = c["ec2"].describe_volumes(VolumeIds=vol_ids)["Volumes"]
        all_enc = all(v.get("Encrypted") for v in vols)
        check("Volumes EBS tous chiffres", all_enc, f"{len(vols)} volumes verifies")

    # 2. Groupes de securite (jamais SSH 0.0.0.0/0, sg-nat sans SSH public, sg-db isole)
    sgs = c["ec2"].describe_security_groups(
        Filters=[{"Name": "tag:Projet", "Values": ["padelbook"]}]
    )["SecurityGroups"]
    for sg in sgs:
        sg_name = sg["GroupName"]
        for perm in sg.get("IpPermissions", []):
            from_p, to_p = perm.get("FromPort"), perm.get("ToPort")
            cidrs = [ip["CidrIp"] for ip in perm.get("IpRanges", [])]
            if from_p == 22 or to_p == 22 or perm.get("IpProtocol") == "-1":
                open_all = "0.0.0.0/0" in cidrs
                check(f"SG {sg_name} sans ouverture SSH/All 0.0.0.0/0", not open_all, str(cidrs))
                if "sg-nat" in sg_name and from_p == 22:
                    check("NAT sans regle SSH directe depuis Internet", not cidrs, str(cidrs))
        if "sg-db" in sg_name:
            check("SG base RDS sans sortie inutile (egress=0)", len(sg.get("IpPermissionsEgress", [])) == 0)

    # 3. Auto Scaling Groups (App >= 2 AZ, NAT >= 1)
    asgs = c["autoscaling"].describe_auto_scaling_groups(
        AutoScalingGroupNames=["padelbook-asg", "padelbook-nat-asg"]
    )["AutoScalingGroups"]
    for asg in asgs:
        in_service = sum(1 for i in asg["Instances"] if i["LifecycleState"] == "InService")
        check(
            f"ASG {asg['AutoScalingGroupName']} operationnel",
            in_service >= asg["MinSize"],
            f"InService={in_service}/{asg['DesiredCapacity']}, AZ={len(asg['AvailabilityZones'])}",
        )

    # 4. RDS MySQL (chiffrement, prive, sauvegardes, Multi-AZ)
    try:
        dbs = c["rds"].describe_db_instances(DBInstanceIdentifier="padelbook-db")["DBInstances"]
        db = dbs[0]
        check("RDS non accessible publiquement", not db["PubliclyAccessible"])
        check("RDS stockage chiffre (AES-256/KMS)", db["StorageEncrypted"])
        check("RDS sauvegardes automatiques >= 1 jour", db["BackupRetentionPeriod"] >= 1, f"{db['BackupRetentionPeriod']}j")
        check("RDS Multi-AZ Standby actif", db["MultiAZ"], f"{db['AvailabilityZone']} / {db.get('SecondaryAvailabilityZone')}", warn=True)
    except ClientError as exc:
        check("Instance RDS padelbook-db presente", False, str(exc))

    # 5. Bucket S3 applicatif (Block Public Access + chiffrement + versioning)
    bucket = f"padelbook-app-{account}"
    try:
        pab = c["s3"].get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"]
        check("S3 Block Public Access complet", all(pab.values()))
        ver = c["s3"].get_bucket_versioning(Bucket=bucket).get("Status") == "Enabled"
        check("S3 versioning active", ver)
        enc = c["s3"].get_bucket_encryption(Bucket=bucket)["ServerSideEncryptionConfiguration"]
        check("S3 chiffrement serveur active", bool(enc.get("Rules")))
    except ClientError as exc:
        check(f"Bucket S3 {bucket} conforme", False, str(exc))

    # 6. Alarmes, notifications SNS e-mail & journaux CloudWatch
    alarms = c["cw"].describe_alarms(AlarmNamePrefix="padelbook-")["MetricAlarms"]
    check("Alarmes CloudWatch configurees (>= 6)", len(alarms) >= 6, f"{len(alarms)} alarmes trouvees")
    topics = [t["TopicArn"] for t in c["sns"].list_topics()["Topics"] if t["TopicArn"].endswith(":padelbook-alertes")]
    if topics:
        subs = c["sns"].list_subscriptions_by_topic(TopicArn=topics[0])["Subscriptions"]
        confirmed = [s for s in subs if s.get("Protocol") == "email" and s.get("SubscriptionArn", "").startswith("arn:")]
        check("Notification e-mail SNS confirmee", bool(confirmed), confirmed[0]["Endpoint"] if confirmed else "en attente de confirmation mail", warn=True)
    else:
        check("Topic SNS padelbook-alertes present", False, "non trouve", warn=True)
    log_groups = {g["logGroupName"] for g in c["logs"].describe_log_groups(logGroupNamePrefix="/padelbook/")["logGroups"]}
    expected_logs = {"/padelbook/nginx", "/padelbook/api", "/padelbook/system"}
    check("Journaux applicatifs et systeme centralises", expected_logs.issubset(log_groups), ", ".join(sorted(log_groups)))

    print()
    print(f"Bilan audit : {ok_count} OK, {warn_count} avertissement(s), {fail_count} echec(s).")
    return 0 if fail_count == 0 else 1


def run_cost_report(c):
    account = c["sts"].get_caller_identity()["Account"]
    ec2_res = c["ec2"].describe_instances(
        Filters=[
            {"Name": "tag:Projet", "Values": ["padelbook"]},
            {"Name": "instance-state-name", "Values": ["pending", "running"]},
        ]
    )
    ec2_count = sum(len(r["Instances"]) for r in ec2_res["Reservations"])
    albs = [lb for lb in c["elbv2"].describe_load_balancers()["LoadBalancers"] if "padelbook" in lb["LoadBalancerName"]]
    dbs = [d for d in c["rds"].describe_db_instances()["DBInstances"] if "padelbook" in d["DBInstanceIdentifier"]]
    snaps = [
        s for s in c["rds"].describe_db_snapshots(SnapshotType="manual")["DBSnapshots"]
        if s["DBSnapshotIdentifier"].startswith("padelbook-manuel-")
    ]
    orphan_vols = c["ec2"].describe_volumes(
        Filters=[{"Name": "tag:Projet", "Values": ["padelbook"]}, {"Name": "status", "Values": ["available"]}]
    )["Volumes"]

    rds_hourly = sum(0.037 if d.get("MultiAZ") else 0.0202 for d in dbs)
    ec2_hourly = ec2_count * 0.0104
    alb_hourly = len(albs) * 0.0305
    ip_count = len(albs) * 2 + min(ec2_count, 2)  # approx IPv4 publiques (ALB 2 AZ + Bastion + NAT)
    ip_hourly = (ip_count * 0.005) if (ec2_count + len(albs)) > 0 else 0.0
    total_hourly = ec2_hourly + alb_hourly + rds_hourly + ip_hourly

    print(f"== Rapport de consommation Boto3 ({account} / {REGION}, {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}) ==")
    print(f"  Instances EC2 actives (App+NAT+Bastion) : {ec2_count:2d}  -> {ec2_hourly:.4f} $/h")
    print(f"  Application Load Balancer               : {len(albs):2d}  -> {alb_hourly:.4f} $/h")
    print(f"  Bases RDS MySQL                         : {len(dbs):2d}  -> {rds_hourly:.4f} $/h")
    print(f"  IPv4 publiques estimees                 : {ip_count:2d}  -> {ip_hourly:.4f} $/h")
    print(f"  Snapshots RDS manuels conserves         : {len(snaps):2d}")
    print(f"  Volumes EBS orphelins (available)       : {len(orphan_vols):2d}")
    print(f"  --------------------------------------------------------")
    print(f"  Cout horaire estime                     : {total_hourly:.4f} $/h (seance 4h ~ {total_hourly * 4:.2f} $)")
    if total_hourly > 0:
        print(f"  Autonomie sur 50 $ si laisse allume     : ~{50.0 / total_hourly:.0f} heures")
    else:
        print("  Statut : PROPRE (0.0000 $/h de compute/reseau actif)")
    return 0


def run_cleanup_idle(c, apply_changes=False, keep_snapshots=2):
    print(f"== Verification / nettoyage ressources orphelines (mode={'APPLY' if apply_changes else 'DRY-RUN'}) ==")
    orphan_vols = c["ec2"].describe_volumes(
        Filters=[{"Name": "tag:Projet", "Values": ["padelbook"]}, {"Name": "status", "Values": ["available"]}]
    )["Volumes"]
    print(f"  Volumes EBS orphelins trouves : {len(orphan_vols)}")
    for v in orphan_vols:
        vid = v["VolumeId"]
        if apply_changes:
            c["ec2"].delete_volume(VolumeId=vid)
            print(f"    -> Volume supprime : {vid}")
        else:
            print(f"    -> [DRY-RUN] Supprimerait volume {vid} ({v['Size']} Go)")

    restore_dbs = [
        d["DBInstanceIdentifier"]
        for d in c["rds"].describe_db_instances()["DBInstances"]
        if d["DBInstanceIdentifier"].startswith("padelbook-db-restore")
    ]
    print(f"  Bases temporaires restore trouvees : {len(restore_dbs)}")
    for dbid in restore_dbs:
        if apply_changes:
            c["rds"].delete_db_instance(DBInstanceIdentifier=dbid, SkipFinalSnapshot=True)
            print(f"    -> Base temporaire supprimee : {dbid}")
        else:
            print(f"    -> [DRY-RUN] Supprimerait base temporaire {dbid}")

    snaps = sorted(
        [
            s for s in c["rds"].describe_db_snapshots(SnapshotType="manual")["DBSnapshots"]
            if s["DBSnapshotIdentifier"].startswith("padelbook-manuel-")
        ],
        key=lambda s: s["SnapshotCreateTime"],
        reverse=True,
    )
    obsolete = snaps[keep_snapshots:]
    print(f"  Snapshots manuels : {len(snaps)} total, conservation des {keep_snapshots} plus recents ({len(obsolete)} ancien(s))")
    for s in obsolete:
        sid = s["DBSnapshotIdentifier"]
        if apply_changes:
            c["rds"].delete_db_snapshot(DBSnapshotIdentifier=sid)
            print(f"    -> Ancien snapshot supprime : {sid}")
        else:
            print(f"    -> [DRY-RUN] Supprimerait ancien snapshot {sid}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Outil Boto3 d'exploitation PadelBook")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audit", help="Audit complet securite & conformite")
    sub.add_parser("cost-report", help="Rapport de cout horaire reel")
    cln = sub.add_parser("cleanup-idle", help="Nettoyage des volumes/snapshots obsoletes")
    cln.add_argument("--apply", action="store_true", help="Applique reellement les suppressions (sinon dry-run)")
    cln.add_argument("--keep-snapshots", type=int, default=2, help="Nombre de snapshots recents a conserver")
    args = parser.parse_args()

    try:
        clients = session_clients()
        if args.cmd == "audit":
            sys.exit(run_audit(clients))
        if args.cmd == "cost-report":
            sys.exit(run_cost_report(clients))
        if args.cmd == "cleanup-idle":
            sys.exit(run_cleanup_idle(clients, apply_changes=args.apply, keep_snapshots=args.keep_snapshots))
    except (BotoCoreError, ClientError) as exc:
        print(f"Erreur AWS Boto3 : {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
