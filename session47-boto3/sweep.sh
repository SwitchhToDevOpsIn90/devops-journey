#!/usr/bin/env bash
# Quick manual sweep of the cost-carrying resources, with short timeouts. Read-only.
export AWS_PROFILE="${AWS_PROFILE:-audit}" AWS_PAGER=""
T="--output text --cli-read-timeout 20 --cli-connect-timeout 10"
for r in eu-north-1 us-east-1; do
  echo "== $r"
  echo "-- EKS clusters:";        aws eks list-clusters --region $r --query 'clusters' $T 2>&1 | head -3
  echo "-- NAT gateways:";        aws ec2 describe-nat-gateways --region $r --filter Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId' $T 2>&1 | head -3
  echo "-- Elastic IPs:";         aws ec2 describe-addresses --region $r --query 'Addresses[].PublicIp' $T 2>&1 | head -3
  echo "-- EBS volumes:";         aws ec2 describe-volumes --region $r --query 'Volumes[].VolumeId' $T 2>&1 | head -3
  echo "-- EC2 instances:";       aws ec2 describe-instances --region $r --filters Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' $T 2>&1 | head -3
  echo "-- Load balancers:";      aws elbv2 describe-load-balancers --region $r --query 'LoadBalancers[].LoadBalancerName' $T 2>&1 | head -3
  echo "-- CloudFormation (eksctl):"; aws cloudformation list-stacks --region $r --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE DELETE_FAILED DELETE_IN_PROGRESS --query "StackSummaries[?starts_with(StackName,'eksctl')].StackName" $T 2>&1 | head -3
done
echo "== done"
