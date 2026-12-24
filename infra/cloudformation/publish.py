"""Run from the repository root after deploying the registry stack."""
import os
import subprocess as sp
import uuid

region = "us-east-1"


def aws(*args):
    return sp.check_output(["aws", *args, "--region", region, "--output", "text"], text=True).strip()


def docker(*args, **kwargs):
    sp.run(["docker", *args], check=True, **kwargs)


if __name__ == "__main__":
    uri = aws("cloudformation", "describe-stacks", "--stack-name", "titanic-demo-registry",
              "--query", "Stacks[0].Outputs[?OutputKey=='Uri'].OutputValue | [0]")
    tag = uuid.uuid4().hex
    if os.getenv("GITHUB_ACTIONS"):
        tag = f"{os.environ['GITHUB_SHA']}-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    image = f"{uri}:{tag}"
    docker("build", "--platform", "linux/arm64", "-t", "titanic:local", ".")
    docker("build", "--platform", "linux/arm64", "-t", image, "-f",
           "infra/cloudformation/release.Dockerfile", "artifacts")
    docker("run", "--rm", image, "python", "-c",
           "from streamlit.testing.v1 import AppTest; "
           "a=AppTest.from_file('app/main.py',default_timeout=45).run(); "
           "a.button[0].click().run(); assert not a.exception and a.subheader")
    docker("login", "--username", "AWS", "--password-stdin", uri.split("/")[0],
           input=aws("ecr", "get-login-password"), text=True)
    docker("push", image)
    print(image)
    if os.getenv("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as env:
            print(f"RELEASE_IMAGE={image}", file=env)
