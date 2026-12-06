# PadelBook : infrastructure AWS 3-tiers

Projet ING-4-CIM. Application de reservation de terrains de padel sur AWS Academy Learner Lab.

## Ce qui est deploye

- L3 : VPC, 6 sous-reseaux, Internet Gateway, groupes de securite, NAT instance.
- L4 : Launch Template, Auto Scaling Group (min 2, max 3, CPU 60%), ALB (health check sur /health).

## Prerequis

Git, Terraform 1.11 ou plus, AWS CLI, Git Bash (sous Windows).

## 1. Identifiants (a chaque session)

1. AWS Academy : Start Lab, AWS Details, Show.
2. Copiez les 3 valeurs dans `~/.aws/credentials`.
3. Verifiez : `aws sts get-caller-identity`

## 2. Construire

```bash
bash scripts/apply.sh
bash scripts/verifier.sh