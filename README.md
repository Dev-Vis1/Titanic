# Titanic survival classifier

[Open the HTTPS demo](https://d113ceg6vlx25b.cloudfront.net/)
Using machine learning to create a model that predicts which passengers survived the Titanic shipwreck

![Alt Text](https://github.com/Dev-Vis1/Titanic/blob/main/giphy.gif)

## Reproduce the model

Use Python 3.13 (tested with 3.13.7) and run these PowerShell commands from
the repository root. See [data setup](Data/README.md) for the local CSVs.
The original [notebooks](notebooks/) are historical references.

```powershell
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m unittest discover -s tests -v
.venv/Scripts/python -m src.titanic.pipeline train
.venv/Scripts/python -m src.titanic.pipeline predict
```

Training reads Data/train.csv and splits passengers by survival class
(80% training, 20% validation, seed 42). Each classifier learns median
imputation for Pclass, Age, SibSp, Parch and Fare from the training rows.
Sex and Embarked use most-frequent imputation and one-hot encoding.
Unseen categories are ignored. Neither tree model requires scaling.

The decision tree and 100-tree random forest compete on validation accuracy.
Ties favor the decision tree. The winner is retrained on all labeled rows.
Validation scores guide selection and do not estimate independent test accuracy.

- `artifacts/metrics.json` records the input SHA-256, split sizes, seed, accuracy, F1 and winner.
- `artifacts/model.joblib` contains preprocessing and the fitted classifier. Load only trusted artifacts.
- `artifacts/predictions.csv` pairs each Data/test.csv PassengerId with a binary Survived prediction in input order.

Both commands support `--input PATH` and `--artifacts DIRECTORY`. Runs overwrite
their outputs. Run prediction again after retraining. Tests use synthetic data.

## Streamlit passenger explorer

After training, run the following command from the project root.

```powershell
.venv/Scripts/python -m streamlit run app/main.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501 and select **Predict survival**. Change one field
and submit again to compare the two most recent profiles in your session.
Serving requires only the trusted model artifact and installed dependencies.

## Docker

Run these PowerShell commands from the repository root with Docker Desktop
in Linux container mode. The image includes Python, dependencies and application
code. A read-only mount supplies the trusted model at runtime. No AWS credentials
are required. The server runs as UID 10001.

### 1. Check Docker and build

```powershell
docker desktop start
docker version
docker compose version
docker compose config --quiet
docker compose --progress plain build web
docker image inspect titanic:local --format '{{.Os}}/{{.Architecture}} user={{.Config.User}}'
```

### 2. Prepare a model

Skip training if you already have a trusted artifacts/model.joblib from the
same dependency versions. Otherwise place train.csv in Data/ and run the
following once. This replaces the local model and metrics. The training
container reads the data and writes only to the mounted artifacts directory
on the host. On Linux, grant UID 10001 write access to that directory.

```powershell
docker run --rm --mount "type=bind,source=$PWD/Data,target=/opt/titanic/Data,readonly" --mount "type=bind,source=$PWD/artifacts,target=/opt/titanic/artifacts" titanic:local python -m src.titanic.pipeline train
Test-Path .\artifacts\model.joblib -PathType Leaf
```

### 3. Start and verify

```powershell
docker compose up -d --wait web
docker compose ps
docker compose logs --tail 30 web
Invoke-RestMethod http://127.0.0.1:8502/_stcore/health
docker compose exec -T web python -c "from streamlit.testing.v1 import AppTest; a=AppTest.from_file('app/main.py',default_timeout=30).run(); a.button[0].click().run(); assert not a.exception; print(a.subheader[0].value)"
```

Open http://127.0.0.1:8502. Docker maps the local port to 8501 inside
the container. The health endpoint checks the server. The last command
also submits the form and checks that inference runs.

### 4. Update or stop

```powershell
# Rebuild after code or dependency changes, or remount a replaced model
docker compose up -d --build --force-recreate --wait web
# Stop and remove this project's container and network, keeping the image and model
docker compose down
```

### Equivalent commands without Compose

Use this route with a trained model and port 8502 free. Stop the Compose
service first if it is running.

```powershell
docker build --progress=plain -t titanic:local .
docker run -d --name titanic-web -p 127.0.0.1:8502:8501 --mount "type=bind,source=$PWD/artifacts/model.joblib,target=/opt/titanic/artifacts/model.joblib,readonly" titanic:local
docker logs titanic-web
docker inspect --format '{{.State.Health.Status}}' titanic-web
docker stop titanic-web
docker rm titanic-web
```

## AWS demo

Use the repository root, an authenticated AWS CLI, Python 3.13 and Docker
Desktop with Linux ARM64 support. No credentials belong in the repository.
The two CloudFormation stacks use us-east-1 and the default VPC. Check that
the first two default subnets by availability zone have internet gateway routes.

The public endpoint uses the default CloudFront certificate and redirects
HTTP to HTTPS. CloudFront disables caching and forwards viewer headers,
cookies and query strings for Streamlit WebSockets. TLS ends at CloudFront.
The origin connection uses HTTP. The load balancer permits only CloudFront
origin-facing addresses and routes requests for this distribution's hostname.
Use fictional profiles. The CloudFront prefix list ID is specific to us-east-1.
Recreating the distribution changes its URL. Check the stack's Url output.
One Linux ARM64 Fargate task runs with 0.5 vCPU and 1 GiB memory. Its public
IP allows outbound access. Only the load balancer can connect to port 8501.
The execution role pulls images and writes CloudWatch logs (seven days).
No application IAM role or AWS keys are passed to Streamlit.

### Deploy from PowerShell

```powershell
$env:AWS_REGION = 'us-east-1'
aws sts get-caller-identity
aws cloudformation deploy --stack-name titanic-demo-registry --template-file infra/cloudformation/registry.yaml --no-fail-on-empty-changeset
# Requires the trusted artifacts/model.joblib from training
py -3.13 infra/cloudformation/publish.py
# Paste the complete image URI including the immutable tag from the last line
$image = Read-Host 'Release image URI'
py -3.13 infra/cloudformation/deploy.py $image
```

The publisher builds the local image and a separate release containing only
the model from artifacts/. It submits a test prediction before pushing to
private ECR. Docker login uses a temporary ECR token via standard input.
Repeat publish and deploy for updates. To roll back, run deploy.py with
a previous image URI. Keep tagged images needed for rollback.

### Verify and inspect

```powershell
$env:AWS_REGION = 'us-east-1'
$outputs = (aws cloudformation describe-stacks --stack-name titanic-demo --output json | ConvertFrom-Json).Stacks[0].Outputs
$url = ($outputs | Where-Object OutputKey -eq Url).OutputValue
Invoke-RestMethod "$url/_stcore/health"
aws elbv2 describe-target-health --target-group-arn ($outputs | Where-Object OutputKey -eq TargetGroup).OutputValue
aws logs tail ($outputs | Where-Object OutputKey -eq LogGroup).OutputValue --since 15m
```

### Tear down

CloudFront, the load balancer, Fargate, public IPv4 addresses, logs, storage and data
transfer can incur charges. Closing the browser leaves AWS running.
Deleting the service stack also deletes its logs.

```powershell
$env:AWS_REGION = 'us-east-1'
aws cloudformation delete-stack --stack-name titanic-demo
aws cloudformation wait stack-delete-complete --stack-name titanic-demo
```

The registry continues to store releases. For permanent removal, open the
private ECR repository named in the registry stack's Name output and
delete its images, including untagged manifests. This removes rollback copies.
Then delete the empty registry.

```powershell
aws cloudformation delete-stack --stack-name titanic-demo-registry
aws cloudformation wait stack-delete-complete --stack-name titanic-demo-registry
```

## GitHub Actions

[View CI/CD runs](https://github.com/Dev-Vis1/Titanic/actions/workflows/release.yml)

Pull requests to main run unit and Streamlit tests, lint CloudFormation,
validate Compose and build the Docker image without AWS credentials.
Pushes to main and manual runs on main also build an ARM64 release, run
a prediction and update the existing titanic-demo stack's Image parameter.
The workflow waits for CloudFormation and checks Streamlit health.
Apply infrastructure template changes separately with administrator credentials.
Protect main and review changes to workflow files and scripts before merging.

The titanic-demo-actions stack owns the GitHub OIDC provider, release role
and private model bucket. It takes the registry physical name, ECS execution
role name and service ARN as Repository, ExecutionRole and ServiceArn.
Its Role and Bucket outputs are the GitHub Actions repository variables
TITANIC_ROLE and TITANIC_BUCKET. No long-lived AWS keys are required.

To release a new trusted model, train locally and run the following in
PowerShell before committing the checksum. Never load untrusted joblib files.

```powershell
$bucket = aws cloudformation describe-stacks --region us-east-1 --stack-name titanic-demo-actions --query "Stacks[0].Outputs[?OutputKey=='Bucket'].OutputValue | [0]" --output text
$hash = (Get-FileHash artifacts/model.joblib).Hash.ToLower()
aws s3api put-object --region us-east-1 --bucket $bucket --key "models/$hash.joblib" --body artifacts/model.joblib --if-none-match '*'
if ($LASTEXITCODE -eq 0) { $hash | Set-Content infra/cloudformation/model.sha256 -Encoding ascii }
```

To retire automation, disable the workflow, remove both repository variables
and empty the model bucket after preserving any needed model versions.
Before deleting titanic-demo-actions, verify no other roles depend on its
account-wide GitHub OIDC provider. Then follow the service teardown above.

## CloudWatch and cost monitoring

[Open the dashboard](https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#dashboards:name=titanic-demo-monitoring)
with an authorized AWS session. The separate monitoring stack discovers
the live resource names. Run from the repository root after provisioning
or replacing the service. Set the BudgetName parameter default in the
template to match an existing monthly USD cost budget if necessary.

```powershell
py -3.13 infra/cloudformation/monitor.py
aws cloudwatch describe-alarms --region us-east-1 --alarm-name-prefix titanic-demo-monitoring --query 'MetricAlarms[].[AlarmName,StateValue]' --output table
```

| Alarm | Trigger |
| --- | --- |
| CPU / memory | At least 80% / 85% for five consecutive minutes |
| Healthy targets | Below one or missing for three minutes |
| Load balancer / target 5xx | Five or more errors per source in five minutes |
| Actual spend | Account budget reaches 50%, 80% or 100% |
| Forecast | Projected monthly spend reaches 100% |
| Budget feed | Three missing hourly samples of actual spend |

EventBridge invokes a read-only budget collector hourly. It publishes five
custom metrics in Titanic/Budget. The dashboard shows account-wide AWS
Budgets data, including other workloads. Billing can lag, and AWS may
omit forecasts. Allow time for the first scheduled sample and evaluation.
If the feed stays missing, inspect the /aws/lambda/titanic-demo-monitoring-budget
log group. These alarms have no notification or shutdown actions. Existing
AWS Budgets subscribers are managed separately.

CloudWatch metrics, alarms, dashboard, Lambda and logs may incur charges.
Delete monitoring before tearing down the service. The existing budget
is independent of this stack.

```powershell
aws cloudformation delete-stack --region us-east-1 --stack-name titanic-demo-monitoring
aws cloudformation wait stack-delete-complete --region us-east-1 --stack-name titanic-demo-monitoring
```
