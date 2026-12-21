from datetime import datetime, timezone

import boto3
from botocore.stub import Stubber

import audit


def make_ec2():
    return boto3.client("ec2", region_name="eu-north-1",
                        aws_access_key_id="test", aws_secret_access_key="test")


def test_finds_unattached_volume():
    ec2 = make_ec2()
    with Stubber(ec2) as s:
        s.add_response("describe_volumes", {"Volumes": [
            {"VolumeId": "vol-1", "Size": 8,
             "CreateTime": datetime(2026, 12, 1, tzinfo=timezone.utc)}]})
        assert audit.unattached_volumes(ec2) == [
            {"id": "vol-1", "gb": 8, "created": "2026-12-01T00:00:00+00:00"}]


def test_finds_stopped_instance():
    ec2 = make_ec2()
    with Stubber(ec2) as s:
        s.add_response("describe_instances", {"Reservations": [
            {"Instances": [{"InstanceId": "i-1", "InstanceType": "t3.micro"}]}]})
        assert audit.stopped_instances(ec2) == [{"id": "i-1", "type": "t3.micro"}]


def test_access_denied_becomes_data():
    ec2 = make_ec2()
    with Stubber(ec2) as s:
        s.add_client_error("describe_volumes", service_error_code="UnauthorizedOperation")
        out = audit.run_check("unattached_volumes", audit.unattached_volumes, ec2)
        assert out == {"check": "unattached_volumes", "error": "UnauthorizedOperation"}
