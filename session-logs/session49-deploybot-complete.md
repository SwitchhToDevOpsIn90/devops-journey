# Session 49: PROJECT DeployBot Complete

A real push, a real cluster, zero-touch deployment, and proof that the safety nets work

## Goal
Take the pipeline built in Sessions 44 to 48 all the way to a live Kubernetes cluster and prove, with real runs, every claim the earlier sessions only wrote down: deploy by digest, signed images, rollback, automatic undo of a bad rollout, graceful shutdown, and a Jenkins build that reaches AWS without any stored access key. Then tear everything down the same day so the account is clean and costs stay inside credits.

## The cluster, time-boxed
- EKS cluster session44-eks in eu-north-1 (Kubernetes 1.34, two t3.small nodes, one NAT gateway). Created at 14:26 and deleted at 21:52 on 22 December, about 7.5 hours, measured gross cost USD 5.63 for December in Cost Explorer (credits excluded), almost all on 22 December: EKS 4.35, EC2-Other (NAT, disks) 0.86, EC2 instances 0.30, VPC 0.11. Covered by credits. The EKS line was 0.73 for normal cluster hours plus 3.63 of extended-support surcharge: Kubernetes 1.34 was already past standard support, so the whole cluster life was billed at about USD 0.60 an hour for the control plane instead of 0.10.
- Admin work used a separate role, eks-admin-session49, trusted only by the CLI user and only until midnight (a DateLessThan condition on the trust policy), reached through its own CLI profile. After teardown the role was deleted and the profile removed.

## The first live deploy, zero touch
- A merge to main runs the full CI (lint, tests on Python 3.12, 3.13 and 3.14, build, smoke, image scan, secrets, config scan, audit tests, secrets self-test), then the ci-ok gate, then deploy.
- Deploy is switched on by one repository variable (DEPLOY_ENABLED), waits for a reviewer on the production environment, signs in to AWS with OIDC (no stored keys), pushes the image by digest, signs it with cosign (keyless), and applies manifests pinned to that digest. The rollout waits up to 180 seconds, then a smoke test and a guardrail check run.
- The approval was given from the terminal with gh api, not in the browser.
- Signature check: ECR holds an untagged sigstore bundle artifact pushed 7 seconds after the image. Later the same day cosign verify (cosign 3.1.7) was run against the image sha256:2e3fb0e4 and passed: the claims, the transparency-log entry (offline) and the certificate chain were checked, with the identity pinned to ci.yml on refs/heads/main and the issuer set to GitHub Actions. Only that one image was verified, not every image.

## Rollback by digest, exercised
- Two good images were needed. PR 80 changed the app greeting from v3 to v4, which gave a second image.
- deploy.yml was dispatched with the older v3 digest (run 51057362615). The cluster went from v4 (sha256:70b3fa6b) back to v3 (sha256:2e3fb0e4) with no rebuild, and the running image was checked on the cluster afterwards.
- First attempt, instead: a rollback to the November image was refused. deploy.yml scans again before it applies anything, and that old image now had 17 HIGH fixable CVEs (busybox, libcrypto3, libssl3, sqlite-libs in the Alpine base). The gate worked as designed. Lesson: a rollback target must be recent enough to pass today's scan.
- Rebuilding the same source gave the same digest (70b3fa6b) again. That is consistent with a reproducible build but does not prove it: layers may have come from cache, and a no-cache rebuild was not run.

## Automatic undo of a failed rollout, exercised
- PR 81 shipped a deliberately bad readiness probe (path /does-not-exist). The new pod stayed 0/1 and was removed after 3 minutes 3 seconds. The two old pods stayed 1/1 Running the whole time, so users saw no outage.
- The job log printed "rollout did not become healthy, restoring the previous revision" and the run was marked failed, which is correct: a failed deploy must not look green.
- PR 82 reverted the bad change and the next run succeeded with the probe back on / and image 70b3fa6b.
- The rollback runbook (Session 48) is no longer labelled unexercised.

## Graceful shutdown, measured live
- terminationGracePeriodSeconds 45 was only set in Session 48. On the live cluster a pod delete finished in 2.8 seconds, with gunicorn draining and exiting cleanly.

## Jenkins without stored keys
- Problem: the Jenkins build used temporary credentials that had to be handed over by hand and expired, so the weekly scan was disabled.
- Fix (PR 83): IAM Roles Anywhere. A private CA made with openssl (EC P-256), a trust anchor, two roles (push and read-only for ECR) and two profiles. The build agent holds a certificate and asks AWS for 15-minute credentials with a pinned, checksum-verified aws_signing_helper (1.8.7) baked into the agent image. The roles trust only this trust anchor and only the certificate name jenkins-builder.
- Proof on the agent: the identity was assumed-role/jenkins-ecr-push, an ECR token was issued, and a call to iam:ListRoles was denied.
- Proof in Jenkins: build 7 of dockerapp-handoff ran on commit c72a163 and finished SUCCESS with "acting as assumed-role/jenkins-ecr-push" and the image in ECR at sha256:62a86b28.
- Hand-off, honestly: the last stage that calls GitHub was skipped because the 7-day GitHub token had expired. The same step was done by hand with gh workflow run deploy.yml and the Jenkins digest. The cluster then ran exactly that digest.
- Signing gap: only the CI deploy job signs images (cosign sign in ci.yml). deploy.yml has no signing step, so the Jenkins-built digest sha256:62a86b28 that was deployed through it carries no signature, and cosign verify on it is expected to fail. Fix options for a later session: add a signing step to deploy.yml (identity deploy.yml on main), or only deploy signed digests.
- Honest limits: the certificate private key is still a secret (any job on that agent can read it), the GitHub dispatch token was the one stored secret left (checked 23 December: that credential is no longer in Jenkins). Keyless removes long-lived AWS keys, not every secret.
- The older Session 41 job (dockerapp-image) had a dead branch setting; fixed to main, but its old Jenkinsfile fails on hash-locked requirements and pushes to an old repository name. It was superseded by dockerapp-handoff and then deleted.

## Teardown and checks
- DEPLOY_ENABLED set to false (confirmed), termination protection turned off on the three eksctl stacks, cluster deleted with eksctl, all cluster resources reported deleted.
- A read-only sweep of EKS, NAT gateways, Elastic IPs, EBS volumes, EC2 instances, load balancers and CloudFormation, in eu-north-1 and us-east-1: all empty.
- The audit tool (audit.py piped into report.py): 0 findings, 0 errors. Note for next time: report.py reads its input from a pipe, so running it alone waits silently. Always run audit.py | report.py.
- The time-boxed admin role was deleted in the console (search confirmed 0 matches) and its CLI profile was removed; only default and audit remain.

## Lessons that stick
- Check the Kubernetes version's support status before creating a cluster: a version past standard support adds USD 0.50 an hour. Estimate the cost per hour from the bill, not from the price list.
- Prove the safety net by breaking things on purpose, then fix it with a revert PR.
- A green gate that has never failed is a guess. A gate that blocks an old image with new CVEs is doing its job, even when it blocks your rollback.
- Rollback targets must be recent. Keep at least two known-good, recently scanned images.
- Deploy jobs share one lock. A deploy waiting for approval blocks every other deploy, which then sit "pending" with no jobs. Approve or cancel the waiting run first.
- Use a bounded wait loop in the terminal (for with a limit), never an endless until loop, so a dropped connection cannot leave it running.
- Time-box admin access with a date condition and delete it the same day.
- Credentials that are short-lived and issued on demand beat credentials that are rotated by hand.

## Open follow-ups
- Cost check done on 23 December (see the cluster section). What is left: look again around 25 December and confirm no new EKS, NAT gateway or EBS lines from 23 December.
- Before the next cluster (Session 50): list the Kubernetes versions in standard support (aws eks describe-cluster-versions) and create the cluster on one of those, so the control plane costs 0.10 an hour, not 0.60. Without that a cluster costs about USD 0.70 an hour all in; with it about 0.27.
- The rollout history (kubectl rollout history) with each revision's change-cause was never viewed on the live cluster. The deploy step sets the annotation, but it is recorded as not seen.
- The legacy Jenkins job dockerapp-image (superseded, always red) was deleted in the Jenkins UI on 22 December. The first attempt hit a 403 "No valid crumb" because the page was stale; reloading the page fixed it.
- Delete the leftover password-hash backup inside the Jenkins container (/var/jenkins_home/devopsadmin-config.bak) from the Jenkins password reset. (Done 22 December.)
- Jenkins credentials checked on 23 December: the global store holds only demo-token, the fake practice credential from Session 39 (used by session39-jenkins/pipelines/02-credentials-masking.groovy to show secret masking); it is harmless and was left in place. aws-jenkins-handoff, aws-ecr-push and gh-actions-dispatch are no longer there, so nothing is left to delete. Before the Jenkins hand-off stage is used again (Session 50), a new gh-actions-dispatch credential with a fresh fine-grained GitHub token must be added.
- Account closure checklist additions: delete the Roles Anywhere trust anchor jenkins-ca, profiles jenkins-push and jenkins-read, and roles jenkins-ecr-push and jenkins-ecr-read. The leaf certificate expires about 21 January 2027; keep the CA key outside git and delete it at closure.
- Small flags: a stale EKS_CLUSTER variable and an old cluster name inside the deploy role policy; optional SECURITY.md; the audit tool could scan all regions and classic load balancers; the pinned gitleaks digest gets no automatic updates.

## Pull requests merged this session
- 80 (0fd215e): app greeting v4, second good image
- 81 (e5d3d9c): deliberate bad readiness probe for the drill
- 82 (7dac40b): revert of 81
- 83 (c72a163): keyless Jenkins identity and pinned helper in the agent image

## Command log
```
# Session 49 command log (abridged; account ID masked as <ACCOUNT_ID>)
# 1. Preflight
cd ~/devops-journey && git switch main && git pull --ff-only
gh variable list | grep DEPLOY_ENABLED
# 2. Admin identity, time-boxed (role trusts the CLI user until midnight)
AWS_PROFILE=eks-admin aws sts get-caller-identity
# 3. Cluster
# cluster session44-eks created with eksctl in eu-north-1 (k8s 1.34, 2x t3.small), using the eks-admin profile
gh variable set DEPLOY_ENABLED --body "true"
# 4. Approve a deploy from the terminal
gh api repos/SwitchhToDevOpsIn90/devops-journey/actions/runs/<run>/pending_deployments --jq '.[].environment.name'
gh api -X POST repos/SwitchhToDevOpsIn90/devops-journey/actions/runs/<run>/pending_deployments -F 'environment_ids[]=27497038778' -f state=approved -f comment='approved from terminal'
# 5. Signature present in ECR
aws ecr describe-images --repository-name flask-docker-app --query 'sort_by(imageDetails,&imagePushedAt)[-3:].[imageTags[0],imageDigest,artifactMediaType]' --no-cli-pager
# 5b. Verify the signature (cosign 3.1.7, identity pinned to ci.yml on main)
cosign verify --certificate-identity-regexp '^https://github.com/SwitchhToDevOpsIn90/devops-journey/\.github/workflows/ci\.yml@refs/heads/main$' --certificate-oidc-issuer https://token.actions.githubusercontent.com $R/flask-docker-app@sha256:2e3fb0e4...   # passed
# 6. Rollback by digest (PR 80 gave a second good image)
gh pr merge 80 --squash --delete-branch
gh workflow run deploy.yml -f image_digest=sha256:2e3fb0e4... -f source=rollback-drill
# 7. Automatic undo drill
gh pr merge 81 --squash --delete-branch     # bad readiness probe
kubectl get pods -w                         # new pod stays 0/1, old pods stay 1/1
gh pr merge 82 --squash --delete-branch     # revert
# 8. Jenkins keyless
bash session49-keyless/01-make-certs.sh
AWS_PROFILE=eks-admin bash session49-keyless/02-aws-setup.sh
bash session49-keyless/03-install-on-agent.sh
bash session49-keyless/04-test-on-agent.sh
gh pr merge 83 --squash --delete-branch
# 9. Hand-off done by hand (GitHub token had expired)
gh workflow run deploy.yml -f image_digest=sha256:62a86b28... -f source=jenkins-7-manual-handoff
# 10. Teardown
gh variable set DEPLOY_ENABLED --body "false"
AWS_PROFILE=eks-admin eksctl delete cluster --name session44-eks --region eu-north-1 --wait
bash session47-boto3/sweep.sh               # all empty
cd session47-boto3 && AWS_PROFILE=audit .venv/bin/python audit.py 2>/dev/null | .venv/bin/python report.py   # 0 findings
# 11. Remove admin access
aws configure list-profiles                 # default, audit
```
