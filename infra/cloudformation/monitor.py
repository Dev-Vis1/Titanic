"""Deploy monitoring against the physical resources of the live service."""
import json
import subprocess as sp

aws = ["aws", "--region", "us-east-1", "--output", "json"]
stack = "titanic-demo-monitoring"

if __name__ == "__main__":
    result = sp.check_output(aws + ["cloudformation", "list-stack-resources",
                                    "--stack-name", "titanic-demo"])
    resources = {r["LogicalResourceId"]: r["PhysicalResourceId"]
                 for r in json.loads(result)["StackResourceSummaries"]}
    params = {
        "Cluster": resources["Cluster"],
        "Service": resources["Service"].split("/")[-1],
        "LoadBalancer": resources["Balancer"].split("loadbalancer/")[1],
        "TargetGroup": resources["Targets"].split(":")[-1],
        "Distribution": resources["Distribution"],
    }
    sp.run(aws + ["cloudformation", "deploy", "--stack-name", stack,
                  "--template-file", "infra/cloudformation/monitoring.yaml",
                  "--capabilities", "CAPABILITY_IAM", "--no-fail-on-empty-changeset",
                  "--parameter-overrides", *[f"{k}={v}" for k, v in params.items()]], check=True)
