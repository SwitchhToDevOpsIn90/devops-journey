import boto3
from botocore.stub import Stubber

import audit


def client(service):
    return boto3.client(service, region_name="eu-north-1",
                        aws_access_key_id="test", aws_secret_access_key="test")


def test_only_unassociated_eips():
    ec2 = client("ec2")
    with Stubber(ec2) as s:
        s.add_response("describe_addresses", {"Addresses": [
            {"PublicIp": "198.51.100.1", "AllocationId": "eipalloc-1"},
            {"PublicIp": "198.51.100.2", "AllocationId": "eipalloc-2",
             "AssociationId": "eipassoc-1"}]})
        assert audit.unassociated_eips(ec2) == [{"ip": "198.51.100.1", "id": "eipalloc-1"}]


def test_rds_and_eks_pages_are_collected():
    rds, eks = client("rds"), client("eks")
    with Stubber(rds) as s:
        s.add_response("describe_db_instances", {"DBInstances": [
            {"DBInstanceIdentifier": "db1", "DBInstanceClass": "db.t3.micro",
             "DBInstanceStatus": "available"}]})
        assert audit.rds_instances(rds) == [
            {"id": "db1", "class": "db.t3.micro", "status": "available"}]
    with Stubber(eks) as s:
        s.add_response("list_clusters", {"clusters": ["c1", "c2"]})
        assert audit.eks_clusters(eks) == [{"name": "c1"}, {"name": "c2"}]


def test_s3_buckets():
    s3 = client("s3")
    with Stubber(s3) as s:
        s.add_response("list_buckets", {"Buckets": [{"Name": "b1"}]})
        assert audit.s3_buckets(s3) == [{"name": "b1"}]
