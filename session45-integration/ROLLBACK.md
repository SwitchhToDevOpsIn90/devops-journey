# Rollback runbook

Deploys go by image digest, and ECR tag immutability is on, so every image we ever pushed is still there unchanged. A rollback is therefore "deploy an older digest" or "revert the commit and let the pipeline ship the result".

Status: written in Session 48 and **exercised live in Session 49**. Path 1 (redeploy an older digest with `deploy.yml`) moved the cluster from v4 back to v3 with no rebuild. Path 2 (`git revert` through a PR) undid a deliberately bad change. The EKS cluster is removed again and `DEPLOY_ENABLED` is `false`, so both deploy jobs skip until the next live session.

## Preconditions
- The cluster exists and the repository variable `DEPLOY_ENABLED` is `true`.
- A reviewer approves the `production` environment (same gate as a normal deploy).

## Path 1: fast, no rebuild (redeploy a known-good digest)
1. Find the last good digest. The deploy step sets a change-cause on each revision (visible in `kubectl rollout history`; not yet seen on a live cluster), or list recent images:
   `aws ecr describe-images --repository-name flask-docker-app --query 'sort_by(imageDetails,&imagePushedAt)[-5:].[imageTags[0],imageDigest,imagePushedAt]' --no-cli-pager`
2. Start the deploy workflow with that digest:
   `gh workflow run deploy.yml -f image_digest=sha256:<digest> -f source=rollback-<reason>`
3. Approve the `production` environment. The workflow re-checks the digest is in our repository, built for amd64, and scans it again before applying.

## Path 2: audit trail (revert the commit)
1. `git revert <bad-commit-sha>` on a branch, open a PR.
2. Let the normal gates run (`ci-ok`), merge. The push to `main` builds, scans and deploys the reverted code as a new image.
3. Use this when the bad change should also disappear from `main`.

## Notes
- Path 1 is faster. Path 2 leaves the repository matching production. After Path 1, still revert the commit so the next merge does not redeploy the bad code.
- A failed rollout undoes itself automatically. Proven in Session 49: a bad readiness probe left the new pod at 0/1, the old pods kept serving, the step restored the previous revision after about 3 minutes and the run was marked failed.
- The target must pass today's scan. `deploy.yml` re-scans before it applies, so a months-old image with new fixable HIGH CVEs is refused even for a rollback. Keep at least two recent known-good images.
- Never move a tag to roll back. Tags are immutable by design.
