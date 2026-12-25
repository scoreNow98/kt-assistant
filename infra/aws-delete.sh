#!/bin/bash
# Deletes the demo server, its disk with all data, its address and its firewall group, so it stops using credits.
set -euo pipefail
export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-ap-south-1} AWS_PAGER=""

read -rp "This deletes the kt-assistant server and all its data for good. Type delete to go on: " answer
[ "$answer" = delete ] || { echo "Nothing was deleted."; exit 1; }

servers=$(aws ec2 describe-instances --filters Name=tag:Name,Values=kt-assistant Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text)
if [ -n "$servers" ]; then
  aws ec2 terminate-instances --instance-ids $servers > /dev/null
  aws ec2 wait instance-terminated --instance-ids $servers
fi
for address in $(aws ec2 describe-addresses --filters Name=tag:Name,Values=kt-assistant --query 'Addresses[].AllocationId' --output text); do
  aws ec2 release-address --allocation-id "$address"
done
for group in $(aws ec2 describe-security-groups --filters Name=group-name,Values=kt-assistant --query 'SecurityGroups[].GroupId' --output text); do
  aws ec2 delete-security-group --group-id "$group" > /dev/null
done
echo "Deleted. Also remove the Bedrock API key in the AWS console."
