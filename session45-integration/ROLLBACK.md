# Rollback runbook

Deploys go by image digest, and ECR tag immutability is on, so every image we ever pushed is still there unchanged. A rollback is therefore "deploy an older digest" or "revert the commit and let the pipeline ship the result".

Status: written in Session 48, **not yet exercised**. The EKS cluster is removed and `DEPLOY_ENABLED` is not `true`, so both deploy jobs skip today. Exercise it at the next live deploy.

## Preconditions
- The cluster exists and the repository variable `DEPLOY_ENABLED` is `true`.
- A reviewer approves the `production` environment (same gate as a normal deploy).

## Path 1: fast, no rebuild (redeploy a known-good digest)
1. Find the last good digest. The deployment's rollout history records who built each revision in its change-cause, or list recent images:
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
- A failed rollout is meant to undo itself automatically. That step has never fired (no rollout has failed), so treat it as untested.
- Never move a tag to roll back. Tags are immutable by design.
