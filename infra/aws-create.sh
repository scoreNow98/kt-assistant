#!/bin/bash
# Creates the demo server: one t4g.small in Mumbai with Docker, a fixed address, and only the web open to everyone.
# Run it in AWS CloudShell (docs/aws.md). infra/aws-delete.sh removes everything it made.
set -euo pipefail
export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-ap-south-1} AWS_PAGER=""

if [ -n "$(aws ec2 describe-instances --filters Name=tag:Name,Values=kt-assistant Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text)" ]; then
  echo "A kt-assistant server already exists here. Nothing was created."; exit 1
fi
read -rp "This uses about \$14 of credits a month until you delete it. Type yes to create it: " answer
[ "$answer" = yes ] || { echo "Nothing was created."; exit 1; }

group=$(aws ec2 create-security-group --group-name kt-assistant --description "KT Assistant web server" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id "$group" --output text --ip-permissions \
  'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0}]' \
  'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0}]' > /dev/null
# The console's Connect button (EC2 Instance Connect) is the only way in over SSH: no key file, not open to the internet.
connect=$(aws ec2 describe-managed-prefix-lists --filters "Name=prefix-list-name,Values=com.amazonaws.$AWS_DEFAULT_REGION.ec2-instance-connect" --query 'PrefixLists[0].PrefixListId' --output text)
aws ec2 authorize-security-group-ingress --group-id "$group" --output text --ip-permissions \
  "IpProtocol=tcp,FromPort=22,ToPort=22,PrefixListIds=[{PrefixListId=$connect}]" > /dev/null

setup=$(mktemp)
cat > "$setup" <<'SETUP'
#!/bin/bash
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
apt-get update && apt-get install -y docker.io docker-compose-v2 docker-buildx git
usermod -aG docker ubuntu
SETUP

# "standard" CPU credits: a busy server slows down instead of using more money.
server=$(aws ec2 run-instances --instance-type t4g.small --credit-specification CpuCredits=standard \
  --image-id "${IMAGE:-resolve:ssm:/aws/service/canonical/ubuntu/server/24.04/stable/current/arm64/hvm/ebs-gp3/ami-id}" \
  --security-group-ids "$group" --metadata-options HttpTokens=required --user-data "file://$setup" \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}' \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=kt-assistant}]' \
  --query 'Instances[0].InstanceId' --output text)
aws ec2 wait instance-running --instance-ids "$server"
address=$(aws ec2 allocate-address --domain vpc --tag-specifications 'ResourceType=elastic-ip,Tags=[{Key=Name,Value=kt-assistant}]' --query AllocationId --output text)
aws ec2 associate-address --instance-id "$server" --allocation-id "$address" > /dev/null
echo "Server $server is starting. Its address is $(aws ec2 describe-addresses --allocation-ids "$address" --query 'Addresses[0].PublicIp' --output text)"
