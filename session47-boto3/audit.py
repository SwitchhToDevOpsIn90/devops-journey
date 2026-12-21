import json
import sys

import boto3
from botocore.exceptions import ClientError


def unattached_volumes(ec2):
    """EBS volumes in state 'available': billed, attached to nothing."""
    found = []
    pages = ec2.get_paginator("describe_volumes").paginate(
        Filters=[{"Name": "status", "Values": ["available"]}]
    )
    for page in pages:
        for v in page["Volumes"]:
            found.append({"id": v["VolumeId"], "gb": v["Size"],
                          "created": v["CreateTime"].isoformat()})
    return found


def stopped_instances(ec2):
    """Stopped EC2 instances: no compute cost, but their disks still bill."""
    found = []
    pages = ec2.get_paginator("describe_instances").paginate(
        Filters=[{"Name": "instance-state-name", "Values": ["stopped"]}]
    )
    for page in pages:
        for r in page["Reservations"]:
            for i in r["Instances"]:
                found.append({"id": i["InstanceId"], "type": i["InstanceType"]})
    return found


def run_check(name, fn, client):
    """Run one check; a permission or API error becomes data, not a crash."""
    try:
        return {"check": name, "items": fn(client)}
    except ClientError as e:
        return {"check": name, "error": e.response["Error"]["Code"]}


def main(region):
    ec2 = boto3.client("ec2", region_name=region)
    report = [
        run_check("unattached_volumes", unattached_volumes, ec2),
        run_check("stopped_instances", stopped_instances, ec2),
    ]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "eu-north-1")
