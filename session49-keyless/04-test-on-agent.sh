#!/usr/bin/env bash
# Does what the pipeline does: temporary credentials from the certificate, as the push role.
set -euo pipefail
C="${AGENT:-jenkins-builder-1}"
docker exec -u jenkins "$C" sh -c '
  set +x; set -e
  . /home/jenkins/keyless/keyless.env
  export AWS_DEFAULT_REGION
  export AWS_CONFIG_FILE=$(mktemp); trap "rm -f $AWS_CONFIG_FILE" EXIT
  printf "[default]\ncredential_process = aws_signing_helper credential-process --certificate /home/jenkins/keyless/jenkins.pem --private-key /home/jenkins/keyless/jenkins.key --trust-anchor-arn %s --profile-arn %s --role-arn %s --region %s --session-duration 900\n" \
    "$TRUST_ANCHOR_ARN" "$PUSH_PROFILE_ARN" "$PUSH_ROLE_ARN" "$AWS_DEFAULT_REGION" > "$AWS_CONFIG_FILE"
  echo "who am I:"; aws sts get-caller-identity --query Arn --output text
  echo "may push (ECR login token):"; aws ecr get-authorization-token --query "authorizationData[0].expiresAt" --output text
  echo "must NOT list roles (expect AccessDenied):"; aws iam list-roles --max-items 1 2>&1 | head -2 || true
' 2>&1 | sed -E 's/[0-9]{12}/<ACCOUNT_ID>/g'
