# Session 47: Python for DevOps, Boto3 Automation

Build a read-only AWS audit tool that flags unused and costly resources

## Goal
Write a Python tool that audits an AWS account for unused or costly resources, runs it with least-privilege temporary credentials, tests it without touching AWS, and ships it through the protected PR pipeline.

## What we built
- audit.py: nine checks across two regions (Stockholm and N. Virginia): unattached EBS volumes, stopped EC2 instances, unassociated Elastic IPs, snapshots, NAT gateways, load balancers, EKS clusters, RDS databases and S3 buckets.
- report.py: reads the audit JSON from a pipe, prints one line per finding with a rough monthly cost, and exits 1 when anything is found, so CI can use it later.
- Pipeline: python audit.py | python report.py. Real result for this account: 17 checks, 0 errors, 2 findings (one stopped t3.micro and one leftover S3 bucket).

## Boto3 patterns that matter
- Use paginators for every list call. A plain describe call silently stops at one page of results.
- Wrap each check so a ClientError becomes data in the report instead of a crash. One denied permission should never hide the other eight results.
- Server-side filters (Filters=[...]) keep the response small; filter in the API, not in Python.
- One client per service per region, created once and reused across checks.
- S3 is global in the listing call, so it runs once, not once per region.

## Least privilege, done properly
- The everyday CLI user was correctly denied every EC2 and CloudWatch read. We did not widen it.
- A separate role, audit-readonly, allows only Describe/List calls on the services we audit. Its trust policy names one principal.
- The CLI user gets one extra permission: sts:AssumeRole on that single role.
- The audit profile in the AWS config uses role_arn plus source_profile. Boto3 assumes the role and gets short-lived credentials. No new access keys exist anywhere.
- Proof: sts get-caller-identity under the audit profile returns an assumed-role ARN.

## Testing without AWS
- botocore Stubber replaces the network. Each test queues the exact response a call should get, then asserts what the function returns.
- Tests cover a found volume, a found stopped instance, access denied turning into data, Elastic IP filtering, RDS and EKS collection, S3 listing and the report maths.
- Fake keys named test are used only to build clients. They are not credentials. 13 tests pass in half a second and cost nothing.

## Honest reporting
- The first version of the report printed $0.00 for the stopped instance. Its 8 GB disk still bills, so zero was the wrong kind of wrong.
- Items the tool cannot price now say so: disk still bills (size not checked), size not checked. The total line reads from priced items only.
- A tool that hides what it does not know is worse than one that says it does not know.

## Held to the repo's own rules
- Hash-locked requirements: requirements.in compiled to requirements.txt with hashes, installed with --require-hashes.
- New audit-tests CI job, added to the ci-ok gate, so the tool's tests run on every PR and a skipped job counts as a failure.
- Dependabot watches the folder weekly.
- The report prints which regions were scanned, so 0 findings can never be read as a whole-account answer.
- The audit-readonly trust and permission policies live in the repo as JSON, with <ACCOUNT_ID> as a placeholder, so the role can be rebuilt.
- 13 tests now, including NAT gateways, snapshots, load balancers and the multi-region loop.

## Shipped through the gate
- Five PRs, all through branch protection with the ci-ok gate and no admin override: #61 nine-check audit tool, #62 cost report, #63 Dockerfile duplicate layer removed, #64 lockfile plus CI plus Dependabot, #67 region visibility plus tests plus IAM policies as code. main ended at 19a9e9b.
- A review of my own merged work found real gaps, and they were fixed the same day rather than logged for later.

## Lessons
- Paginate everything, or the audit lies by omission.
- Errors are data. A failed check is a result, not a crash.
- Do not widen a user's permissions to make a tool work. Give the tool its own role.
- IAM is global, so the console region selector is locked there. Open the service console by its regional URL instead.
- A stopped EC2 instance costs nothing for compute, but its disk keeps billing.
- Say what you did not measure. An unknown is not a zero.
- Read the diff when a count surprises you. A line count off by one hid a duplicated layer.
- A tool that runs in a pipeline needs the same locks, tests and watchers as the app it serves.

## Open follow-ups
- Add disk-size lookup for stopped instances and bucket size from CloudWatch, then price them.
- Add a check for old unused IAM access keys and idle load balancers.
- Run the audit on a schedule in GitHub Actions through the OIDC role (needs a read-only role the workflow may assume).
- Decide what to do with the leftover S3 bucket before the Free plan closes: export anything needed, then empty and delete it.
- Decide whether to terminate the stopped t3.micro (about 67 cents a month from credits).
- Merge or close the two new Dependabot PRs (an actions group and a ruff bump) after their checks.
- Check all enabled regions automatically (needs ec2:DescribeRegions added to the role).
- Add classic load balancers to the audit.

## Command log
```
# Session 47 command log (account ID masked as <ACCOUNT_ID>)
# 1. Environment
cd ~/devops-journey/session47-boto3
python3 -m venv .venv && source .venv/bin/activate
pip install boto3 pytest
aws sts get-caller-identity --no-cli-pager
# 2. First version of the tool and tests
python -m pytest -q
python audit.py
# 3. Read-only role: created in the IAM console as the admin user
#    Role audit-readonly: trust = the CLI user only; inline policy audit-list-only (Describe/List actions)
#    CLI user: inline policy assume-audit-readonly = sts:AssumeRole on that one role
# 4. Profile that assumes the role
printf '\n[profile audit]\nrole_arn = arn:aws:iam::<ACCOUNT_ID>:role/audit-readonly\nsource_profile = default\nregion = eu-north-1\n' >> ~/.aws/config
aws sts get-caller-identity --profile audit --no-cli-pager --query Arn --output text
AWS_PROFILE=audit python audit.py
# 5. Nine checks, two regions, more tests
python -m pytest -q
AWS_PROFILE=audit python audit.py > /tmp/r.json
git switch -c session47-boto3-audit && git add session47-boto3 && git commit && git push -u origin session47-boto3-audit && gh pr create --fill
gh pr checks 61 --watch
gh pr merge 61 --squash --delete-branch
# 6. Cost report
AWS_PROFILE=audit python audit.py 2>/dev/null | python report.py; echo "exit=$?"
python -m pytest -q    # 8 passed
git switch -c session47-cost-report && git add session47-boto3 && git commit && git push -u origin session47-cost-report && gh pr create --fill
gh pr merge 62 --squash --delete-branch   # main at 523de0f
# 7. Review follow-ups
grep -n "apk upgrade" session22-dockerfile/Dockerfile   # found the duplicate
git switch -c session47-dockerfile-dedupe && sed -i '' '8{/apk upgrade/d;}' session22-dockerfile/Dockerfile && git --no-pager diff
gh pr merge 63 --squash --delete-branch   # main at 3f30ced
pip install pip-tools && pip-compile --generate-hashes --strip-extras -o requirements.txt requirements.in
actionlint .github/workflows/ci.yml && echo LINT_OK
gh pr merge 64 --squash --delete-branch   # main at 90b680e
(cd session47-boto3 && python -m pytest -q)   # 13 passed
gh pr merge --squash --delete-branch   # PR 67, main at 19a9e9b
```
