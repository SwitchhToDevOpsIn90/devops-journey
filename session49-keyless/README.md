# Keyless AWS identity for Jenkins (IAM Roles Anywhere)

Jenkins runs outside AWS, so it cannot use an instance role or GitHub OIDC. Instead of a stored access key, the builder agent holds a short-lived **client certificate**. IAM Roles Anywhere checks it against our private CA and returns **15-minute** credentials for one of two roles.

| Role | May do |
|---|---|
| `jenkins-ecr-push` | log in to ECR and push to the one repository |
| `jenkins-ecr-read` | read the one repository (weekly scanner) |

Both roles trust only: this account's trust anchor **and** a certificate whose subject is `CN=jenkins-builder`.

## Files
- `01-make-certs.sh` private CA (60 days) and the Jenkins certificate (30 days). Keys go to `~/jenkins-keyless`, outside the repository.
- `02-aws-setup.sh` trust anchor, roles, profiles (run with the admin profile). Writes `keyless.env` next to the keys.
- `03-install-on-agent.sh` installs the pinned, checksum-verified helper and the certificate into the builder agent.
- `04-test-on-agent.sh` shows the identity, a permitted call and a denied call.
- `trust-policy.json`, `permissions-push.json` (read permissions are in `session45-integration/iam/`).

## Honest limits
- The certificate's private key is still a secret. It cannot be used as an AWS key, its credentials live 15 minutes, it only works for the named subject, and the trust anchor can be disabled to revoke it.
- Any job on that agent can read the key file. A real team would put the key in a hardware or OS key store.
- The helper and certificate were copied into the running container. `session41-jenkins-docker/agent/Dockerfile` now pins the helper for a rebuilt image; the certificate is still copied in by `03-install-on-agent.sh`.
- Certificates expire. Renew by running `01` into a new directory (or re-issuing from the CA) and `03` again.

## Revoke
`aws rolesanywhere update-trust-anchor --trust-anchor-id <id> --no-enabled` stops every certificate from this CA at once. Delete the roles, profiles and trust anchor to remove it.
