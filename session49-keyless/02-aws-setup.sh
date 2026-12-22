#!/usr/bin/env bash
# Creates the Roles Anywhere trust anchor, two least-privilege roles and two profiles.
# Run as the time-boxed admin profile. Prints ARNs with the account id masked.
set -euo pipefail
export AWS_PROFILE="${AWS_PROFILE:-eks-admin}" AWS_REGION=eu-north-1 AWS_DEFAULT_REGION=eu-north-1 AWS_PAGER=""
DIR="${KEYLESS_DIR:-$HOME/jenkins-keyless}"
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mask() { sed -E 's/[0-9]{12}/<ACCOUNT_ID>/g'; }
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"

python3 - "$DIR/ca.pem" > "$TMP/source.json" <<'PY'
import json, sys
print(json.dumps({"sourceType": "CERTIFICATE_BUNDLE",
                  "sourceData": {"x509CertificateData": open(sys.argv[1]).read()}}))
PY
export TRUST_ANCHOR_ARN="$(aws rolesanywhere create-trust-anchor --name jenkins-ca --enabled \
  --source "file://$TMP/source.json" --query 'trustAnchor.trustAnchorArn' --output text)"
echo "trust anchor: $(echo "$TRUST_ANCHOR_ARN" | mask)"

envsubst '${TRUST_ANCHOR_ARN}' < "$HERE/trust-policy.json" > "$TMP/trust.json"
envsubst '${AWS_ACCOUNT_ID}' < "$HERE/permissions-push.json" > "$TMP/perm-push.json"
envsubst '${AWS_ACCOUNT_ID}' < "$HERE/../session45-integration/iam/jenkins-read-role-permissions.json" > "$TMP/perm-read.json"

: > "$DIR/keyless.env"; chmod 600 "$DIR/keyless.env"
echo "TRUST_ANCHOR_ARN=$TRUST_ANCHOR_ARN" >> "$DIR/keyless.env"
for kind in push read; do
  role_arn="$(aws iam create-role --role-name "jenkins-ecr-$kind" \
    --assume-role-policy-document "file://$TMP/trust.json" \
    --description "Jenkins via Roles Anywhere ($kind)" --query Role.Arn --output text)"
  aws iam put-role-policy --role-name "jenkins-ecr-$kind" --policy-name "ecr-$kind" \
    --policy-document "file://$TMP/perm-$kind.json"
  profile_arn="$(aws rolesanywhere create-profile --name "jenkins-$kind" --enabled \
    --role-arns "$role_arn" --duration-seconds 900 --query 'profile.profileArn' --output text)"
  echo "$kind role:    $(echo "$role_arn" | mask)"
  echo "$kind profile: $(echo "$profile_arn" | mask)"
  K="$(echo "$kind" | tr a-z A-Z)"
  echo "${K}_ROLE_ARN=$role_arn" >> "$DIR/keyless.env"
  echo "${K}_PROFILE_ARN=$profile_arn" >> "$DIR/keyless.env"
done
echo "AWS_DEFAULT_REGION=eu-north-1" >> "$DIR/keyless.env"
echo "written: $DIR/keyless.env (not in the repository)"
