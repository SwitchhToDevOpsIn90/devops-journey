import datetime
import json

import boto3
from botocore.stub import Stubber

import audit


def client(service):
    return boto3.client(service, region_name="eu-north-1",
                        aws_access_key_id="test", aws_secret_access_key="test")


def test_nat_gateways():
    ec2 = client("ec2")
    with Stubber(ec2) as s:
        s.add_response("describe_nat_gateways", {"NatGateways": [{"NatGatewayId": "nat-1"}]})
        assert audit.nat_gateways(ec2) == [{"id": "nat-1"}]


def test_snapshots():
    ec2 = client("ec2")
    with Stubber(ec2) as s:
        s.add_response("describe_snapshots", {"Snapshots": [
            {"SnapshotId": "snap-1", "VolumeSize": 8,
             "StartTime": datetime.datetime(2026, 1, 1)}]})
        assert audit.snapshots(ec2) == [
            {"id": "snap-1", "gb": 8, "started": "2026-01-01T00:00:00"}]


def test_load_balancers():
    elb = client("elbv2")
    with Stubber(elb) as s:
        s.add_response("describe_load_balancers", {"LoadBalancers": [
            {"LoadBalancerName": "lb1", "Type": "application"}]})
        assert audit.load_balancers(elb) == [{"name": "lb1", "type": "application"}]


def test_main_scans_every_region_and_s3_once(monkeypatch, capsys):
    monkeypatch.setattr(audit, "CHECKS", [
        ("a", "ec2", lambda c: [1], "region"),
        ("s", "s3", lambda c: [2], "global")])
    monkeypatch.setattr(audit.boto3, "client", lambda *a, **k: object())
    audit.main(["r1", "r2"])
    report = json.loads(capsys.readouterr().out)
    assert [(r["check"], r["region"]) for r in report] == [
        ("a", "r1"), ("s", "global"), ("a", "r2")]
