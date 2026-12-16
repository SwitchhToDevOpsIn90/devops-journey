# Session 46 — Pipeline Security and Secrets

@SwitchToDevOpsIn90 · 16 Dec 2026 · Core DevOps

**Goal:** No secrets anywhere in the pipeline — ever. Every change that reaches the shipped image is scanned, recorded and traceable, and nobody uses the root account day to day.

## 1. Identity: no long-lived credentials

- Audited the GitHub Actions to AWS trust: the OIDC role gha-devops-journey-deploy trusts one subject only (repo SwitchhToDevOpsIn90/devops-journey, environment production) and audience sts.amazonaws.com. No wildcard sub, no stored AWS keys anywhere.
- Checked the permission side separately in the IAM policy simulator: trust policy answers who can assume the role, permission policy answers what the role can do.
- Created a dedicated admin identity (admin-ops: console password, MFA, AdministratorAccess, no access keys). Root has MFA and 0 access keys and is kept for account-level tasks only. IAM billing access was activated once from root so admin-ops can read the Billing pages.
- The everyday CLI user (mac-cli-user) stays least-privilege: it was refused when it tried to change an ECR setting, which is the design working, not a fault.
- Reviewed the unused IAM user serverwatch-app (no console access, no MFA, no access keys, S3 full access plus an inline SNS/CloudWatch policy) and deleted it.

## 2. Secrets: detect and block

- GitHub secret scanning, push protection and Dependabot are on (the repo is public).
- Added a gitleaks job (action pinned by commit SHA) to ci.yml and put it in the ci-ok gate, so a leaked secret fails the required check.
- ci-ok treats a skipped needed job as a failure, so a gate can never pass by being skipped.

## 3. Code and configuration scanning

- CodeQL default setup (Python and GitHub Actions). First scan found one real medium alert (py/stack-trace-exposure in session24-compose/app.py): the error handler returned str(e) to the client. Fixed by logging server-side and returning a generic message; the alert closed itself after the scan on main.
- Trivy config scan job (HIGH,CRITICAL, SARIF uploaded to code scanning, category trivy-config, upload skipped for Dependabot because its token is read-only). Hardened the Kubernetes manifest with readOnlyRootFilesystem: true after proving the container runs read-only (HTTP 200, no write errors). Gate proven both ways: scoped scan exit 0, a known-bad lab folder exit 1.
- A stale base-image digest made the image scan fail; refreshed the pinned python:3.13-alpine digest.

## 4. Supply chain: SBOM, signing, immutability

- SBOM generated on every CI scan (CycloneDX 1.6, 37 components) and kept as a 90-day build artifact.
- Deploy job now signs the pushed image digest with cosign keyless signing (id-token: write). It is merged but not yet executed, because it only runs on a real deploy.
- Deploy push is skipped if the commit tag already exists in ECR: found means skip, ImageNotFoundException means push, anything else means fail loudly. Tested locally with a stub harness for all three cases and linted.
- ECR tag immutability on flask-docker-app set to IMMUTABLE (done by admin-ops in the console, verified from the terminal). Re-pushing an existing tag is now refused by the registry itself.
- Every uses: line in ci.yml, deploy.yml and the deploy-eks action is pinned to a 40-character commit SHA (verified by grep). Dependabot bumps (gitleaks, configure-aws-credentials, Flask 3.1.3, ruff) were merged after verifying each SHA against the upstream tag.

## 5. Review gates and scheduled scan

- CODEOWNERS added for .github/, session22-dockerfile/ and session44-github-actions-cd/; GitHub's codeowners/errors API returns 0 errors. Enforcement (require review from code owners) waits until a second person exists, because a solo author cannot approve their own PR.
- New workflow weekly-image-scan: every Monday 03:17 UTC, builds the image from main, scans with Trivy and uploads to code scanning (category trivy-weekly-image). Manual run passed in 41 seconds with 0 results. Nothing is deployed right now, so it scans the main build; later it can read the ECR digest.

## 6. Free plan decision

- AWS Free plan ends about 10 Jan 2027 (the earlier of six months or credits used up). Decision: do not upgrade. The account closes then; content is kept 90 days and erased about 10 Apr 2027.
- Goal: finish all 90 sessions inside that window. Sessions that need live AWS are scheduled first; the rest can run locally. Create clusters at the start of an AWS session and destroy them at the end so the remaining credits last.
- Budgets exist (zero-spend, monthly cost, serverwatch monthly), all healthy; the December bill estimate is USD 0.00 after credits.

## Late fixes (same day)

- PR #57: removed the `production` tag step from the deploy-eks action. ECR tag immutability is on, so a moved tag would have been refused at the last step of the second deploy. Nothing read the tag. The Session 45 README and log were corrected.
- PR #58: actionlint (shellcheck SC2337) flagged `echo | grep -q` under pipefail in the skip-push check; replaced with a here-string. Lint is clean. Final commit on main: 2ff32f6.

## Lessons that stick

- Trust policy decides who can assume a role; permission policy decides what it can do. Check them separately.
- A security gate that can be skipped is not a gate: ci-ok fails when a needed job is skipped.
- Pin third-party actions by SHA and verify the SHA against the upstream tag before merging a bump.
- Immutable tags mean re-runs must check before pushing; build the skip logic in the same change.
- Least privilege working shows up as AccessDenied. Use the admin identity for the change instead of widening the daily user.
- A scan result is evidence only if the gate is proven to fail on bad input as well as pass on good input.
- Turning on a registry rule means searching the repo for every step the rule now breaks.

## Open follow-ups

- Run the cosign signing step and verify the signature at the next real deploy.
- Enable required code-owner review once a second person has access.
- Run the shipped image with a production server (gunicorn) instead of Flask's dev server; graceful shutdown.
- Clean up the stale EKS_CLUSTER variable and the old cluster statement in the deploy role policy.
- Add a second MFA device to root; consider SECURITY.md and private vulnerability reporting.
- Jenkins pushes jenkins-<short-sha> tags: a rebuild of an already-pushed commit is now rejected (lab pipeline).
- Before 10 Jan 2027: export anything not in git (S3 buckets), review Payment Cryptography, KMS and Glue lines on the December bill, confirm budget alert recipients.
