"""Deploy a published release to two default public subnets."""
import subprocess
import sys
from publish import aws, region

image = sys.argv[1]
vpc = aws("ec2", "describe-vpcs", "--filters", "Name=is-default,Values=true",
          "--query", "Vpcs[0].VpcId")
subnets = aws("ec2", "describe-subnets", "--filters", f"Name=vpc-id,Values={vpc}",
              "Name=default-for-az,Values=true", "Name=map-public-ip-on-launch,Values=true",
              "--query", "sort_by(Subnets,&AvailabilityZone)[].SubnetId").split()
if len(subnets) < 2:
    raise SystemExit("Two default public subnets are required")
stack = "titanic-demo"
subprocess.run(["aws", "cloudformation", "deploy", "--region", region,
                "--stack-name", stack, "--template-file", "infra/cloudformation/service.yaml",
                "--capabilities", "CAPABILITY_IAM", "--no-fail-on-empty-changeset",
                "--parameter-overrides", f"Vpc={vpc}", "Subnets=" + ",".join(subnets[:2]),
                f"Image={image}"], check=True)
print(aws("cloudformation", "describe-stacks", "--stack-name", stack,
          "--query", "Stacks[0].Outputs[?OutputKey=='Url'].OutputValue | [0]"))
