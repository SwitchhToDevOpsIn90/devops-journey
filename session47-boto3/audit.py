import json
import sys

import boto3
from botocore.exceptions import ClientError


def unattached_volumes(ec2):
    found = []
    for page in ec2.get_paginator("describe_volumes").paginate(
            Filters=[{"Name": "status", "Values": ["available"]}]):
        for v in page["Volumes"]:
            found.append({"id": v["VolumeId"], "gb": v["Size"],
                          "created": v["CreateTime"].isoformat()})
    return found


def stopped_instances(ec2):
    found = []
    for page in ec2.get_paginator("describe_instances").paginate(
            Filters=[{"Name": "instance-state-name", "Values": ["stopped"]}]):
        for r in page["Reservations"]:
            for i in r["Instances"]:
                found.append({"id": i["InstanceId"], "type": i["InstanceType"]})
    return found


def unassociated_eips(ec2):
    """Elastic IPs not attached to anything: billed hourly."""
    return [{"ip": a["PublicIp"], "id": a.get("AllocationId")}
            for a in ec2.describe_addresses()["Addresses"]
            if "AssociationId" not in a]


def snapshots(ec2):
    found = []
    for page in ec2.get_paginator("describe_snapshots").paginate(OwnerIds=["self"]):
        for s in page["Snapshots"]:
            found.append({"id": s["SnapshotId"], "gb": s["VolumeSize"],
                          "started": s["StartTime"].isoformat()})
    return found


def nat_gateways(ec2):
    """Running NAT gateways: roughly $32 a month each."""
    found = []
    for page in ec2.get_paginator("describe_nat_gateways").paginate(
            Filter=[{"Name": "state", "Values": ["available"]}]):
        for n in page["NatGateways"]:
            found.append({"id": n["NatGatewayId"]})
    return found


def load_balancers(elbv2):
    found = []
    for page in elbv2.get_paginator("describe_load_balancers").paginate():
        for lb in page["LoadBalancers"]:
            found.append({"name": lb["LoadBalancerName"], "type": lb["Type"]})
    return found


def eks_clusters(eks):
    found = []
    for page in eks.get_paginator("list_clusters").paginate():
        found.extend({"name": n} for n in page["clusters"])
    return found


def rds_instances(rds):
    found = []
    for page in rds.get_paginator("describe_db_instances").paginate():
        for d in page["DBInstances"]:
            found.append({"id": d["DBInstanceIdentifier"],
                          "class": d["DBInstanceClass"], "status": d["DBInstanceStatus"]})
    return found


def s3_buckets(s3):
    return [{"name": b["Name"]} for b in s3.list_buckets()["Buckets"]]


# (check name, boto3 service, function, scope)
CHECKS = [
    ("unattached_volumes", "ec2", unattached_volumes, "region"),
    ("stopped_instances", "ec2", stopped_instances, "region"),
    ("unassociated_eips", "ec2", unassociated_eips, "region"),
    ("snapshots", "ec2", snapshots, "region"),
    ("nat_gateways", "ec2", nat_gateways, "region"),
    ("load_balancers", "elbv2", load_balancers, "region"),
    ("eks_clusters", "eks", eks_clusters, "region"),
    ("rds_instances", "rds", rds_instances, "region"),
    ("s3_buckets", "s3", s3_buckets, "global"),
]


def run_check(name, fn, client):
    """A permission or API error becomes data, not a crash."""
    try:
        return {"check": name, "items": fn(client)}
    except ClientError as e:
        return {"check": name, "error": e.response["Error"]["Code"]}


def main(regions):
    report, s3_done = [], False
    for region in regions:
        clients = {}
        for name, svc, fn, scope in CHECKS:
            if scope == "global":
                if s3_done:
                    continue
                s3_done = True
            if svc not in clients:
                clients[svc] = boto3.client(svc, region_name=region)
            result = run_check(name, fn, clients[svc])
            result["region"] = "global" if scope == "global" else region
            report.append(result)
    print(json.dumps(report, indent=2))
    findings = sum(len(r.get("items", [])) for r in report)
    errors = sum(1 for r in report if "error" in r)
    print(f"{findings} findings, {errors} errors", file=sys.stderr)


if __name__ == "__main__":
    main((sys.argv[1] if len(sys.argv) > 1 else "eu-north-1,us-east-1").split(","))
