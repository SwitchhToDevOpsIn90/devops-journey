# Session 48: DeployBot Part 1

A hardened, self-proving build-test-package pipeline

## Goal
Close the gaps in the build, test and package pipeline: a production server that shuts down cleanly, a scanner that finds what actually ships, a secrets gate that is proven to fail, a written rollback path, and a wider test matrix. Every change goes through branch protection and the ci-ok gate.

## Clean shutdown with gunicorn
- Measured first. The Flask dev server running as PID 1 does not handle SIGTERM: docker stop took 3.3 seconds and the container exited with code 137, which means it was killed, not stopped.
- Replaced it with gunicorn 27.0.1, hash-locked into the requirements file the same way as before (uv pip compile, Python 3.13, hashes).
- Flags that matter: --graceful-timeout 30 lets in-flight requests finish on SIGTERM; --worker-tmp-dir /dev/shm keeps workers happy under a read-only root filesystem; --access-logfile - sends access logs to the container log.
- Measured again with the image running under docker run --read-only: docker stop took 0.5 seconds and the exit code was 0, a clean shutdown. The CI smoke job now also stops the container and fails unless the exit code is 0 (PR 75). Proven both ways: on a throwaway branch that reverted gunicorn it failed with exit 137 after about 10 seconds, and on the real branch it passed. The throwaway PR was closed unmerged.

## A scanner that finds what ships
- The weekly Jenkins scan resolved the ECR tag production. That tag no longer exists, because ECR tag immutability forbids moving a tag, so the default scan could never find an image.
- New default: leave IMAGE_TAG empty and the scan resolves the most recently pushed image with sort_by(imageDetails,&imagePushedAt)[-1]. A tag still works for a one-off check.
- The ECR query was run against the real repository and the shell block was syntax-checked with bash -n. It was re-run on 22 December and the output was seen: newest image tag jenkins-e57efec, pushed 2026-11-23.

## A gate that has proven it can fail
- A scanner that has never failed is a guess. The new secrets-selftest job runs gitleaks twice from a container image pinned by digest (v8.30.1): it must pass a clean folder and fail a folder holding a planted token.
- The planted token is generated at runtime from random data, so the repository never contains anything that looks like a secret.
- The job sits inside the ci-ok gate, so a skipped or failed self-test blocks every merge.
- Known limits: the self-test proves the pinned container image catches a planted token, not the gitleaks action that the secrets job runs. Dependabot does not watch that digest, so it gets no update PRs and must be reviewed by hand.

## Rollback, written down
- Two paths. Fast: dispatch deploy.yml with an older image digest (no rebuild). Audit trail: git revert the bad commit through a PR and let the pipeline ship it.
- Because ECR tags are immutable and deploys are by digest, every previous image is still available unchanged.
- The runbook is labelled unexercised on purpose: no cluster exists yet, so both deploy jobs skip. It gets its first real test at the next live deploy.

## Wider test matrix
- The test matrix now covers Python 3.12, 3.13 and 3.14. The 3.14 job passed, so the app and its locked dependencies are ready for a runtime move when we choose one.
- Other fixes this session: the Dockerfile's duplicated apk upgrade layer was removed after a review, the Session 45 README now says one consistent thing about the production tag, and two Dependabot bumps were merged after verifying the new action SHA against the upstream tag.

## Lessons
- Measure before you change. 3.3 s with exit 137 became 0.5 s with exit 0, and the numbers prove the fix.
- A gate you have never seen fail is a guess. Make it fail on purpose, in CI, every time.
- Generate test secrets at runtime so the repo never holds one.
- After any scripted edit, read the diff before committing. A duplicated block was caught that way.
- Immutable tags change what every default means. Anything that read a moving tag needs a new default.
- Write the rollback down before you need it, and label it untested until it has run.

## Open follow-ups
- Fix the dead branch in the Session 41 Jenkins job (a setting inside the Jenkins job, not a repo file). Planned for Session 49, with live Jenkins.
- Give Jenkins a permanent identity without stored access keys. Planned for Session 49.
- Exercise the rollback runbook, the cosign signing step and the automatic undo at the first live deploy in Session 49.
- terminationGracePeriodSeconds: 45 is set in session44-github-actions-cd/k8s/app.yaml (PR 75), so a full 30 second graceful shutdown is not cut off. It is set, not exercised, until a live rollout in Session 49.
- Move the app to Python 3.14 if we choose to, now that the matrix is green.

## Command log
```
# Session 48 command log (account ID masked as <ACCOUNT_ID>)
# 1. Starting state
cd ~/devops-journey && git switch main && git pull --ff-only
ls .github/workflows
aws ecr describe-images --repository-name flask-docker-app --query 'imageDetails[].imageTags' --no-cli-pager
# 2. Measure the old behaviour
docker build -q -t dockerapp:before . && docker run -d --name before -p 5055:5000 dockerapp:before
time docker stop before; docker inspect before --format 'exit={{.State.ExitCode}}'   # 3.3s, exit=137
# 3. gunicorn, hash-locked
printf 'flask==3.1.3\ngunicorn==27.0.1\n' > requirements.in
uv pip compile requirements.in --python-version 3.13 --generate-hashes -o requirements.txt
docker run -d --read-only --name after -p 5056:5000 dockerapp:after
time docker stop after; docker inspect after --format 'exit={{.State.ExitCode}}'   # 0.5s, exit=0
gh pr merge --squash --delete-branch   # PR 70, main at ba9fa36
# 4. Scanner default
aws ecr describe-images --repository-name flask-docker-app --query 'sort_by(imageDetails,&imagePushedAt)[-1].[imageTags[0],imagePushedAt]' --no-cli-pager
bash -n /tmp/blk.sh   # SYNTAX_OK
gh pr merge --squash --delete-branch   # PR 71, main at 8ac01c1
# 5. Secrets self-test
V=$(gh api repos/gitleaks/gitleaks/releases/latest --jq .tag_name)
docker buildx imagetools inspect ghcr.io/gitleaks/gitleaks:$V | head -4
actionlint .github/workflows/ci.yml && echo LINT_OK
gh pr merge --squash --delete-branch   # PR 72, main at d25ab9d
# 6. Rollback runbook and test matrix
gh pr merge --squash --delete-branch   # PR 73, main at caaa0ba
# 7. Shutdown test in CI, grace period
gh pr create --draft --fill   # throwaway branch reverting gunicorn: smoke failed, exit code after docker stop: 137, PR 77 closed
gh pr merge --squash --delete-branch   # PR 75: smoke green with gunicorn
aws ecr describe-images --repository-name flask-docker-app --query 'sort_by(imageDetails,&imagePushedAt)[-1].[imageTags,imageDigest,imagePushedAt]' --output json --no-cli-pager   # jenkins-e57efec
```
