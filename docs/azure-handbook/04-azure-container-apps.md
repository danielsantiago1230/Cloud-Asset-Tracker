# 04 — Azure Container Apps

[Handbook index](README.md) · [Previous: ACR](03-azure-container-registry.md)

## Objective and status

Deploy the API to Azure Container Apps. Store application data in Neon PostgreSQL. Verify that the cloud API works without local containers.

**Status: DEPLOYED AND FUNCTIONALLY VERIFIED, per the project task record.** Neon provisioning, schema migrations, image deployment, secret reference checks, API requests, and persistence checks are complete. The cloud API also responded after local Docker shutdown.

This chapter uses the user's completion report as evidence. Azure and Neon were not inspected during this documentation update. The commands are sanitized reproduction examples. They are not an exact terminal transcript. Outputs show expected shapes, not captured results. Example resource and secret names are reusable labels.

## Prerequisites

Complete Chapters 01 through 03. Use the intended Azure subscription. Use an account that can create resources, assign an identity, and create scoped role assignments. Resource creation permission alone does not grant role assignment permission.

For host-side migrations, use a local Python 3.14 environment with the dependencies in `backend/requirements.txt` already installed. Use Azure CLI with the `containerapp` extension. Use Python 3 to generate the temporary deployment document. Run commands from the repository root unless stated otherwise.

Do not run these commands against the existing deployment without reviewing the target and changes. Do not enable shell tracing or CLI debug output when handling secrets. Keep private values out of terminal recordings and shared logs.

## Architecture and concepts

Azure Container Apps runs the API image. An environment provides the platform boundary for related apps. This environment uses workload profiles with the built-in Consumption profile. It has no persistent log destination.

A revision is a snapshot of revision-scoped configuration. A replica is a running instance of a revision. The app has a minimum of zero replicas and a maximum of one. These limits do not prove that scale-to-zero has occurred. A cold start can delay a request while a replica starts. Multiple active revisions can affect total replica usage. See [scaling behavior](https://learn.microsoft.com/en-us/azure/container-apps/scale-app).

A user-assigned managed identity authenticates image pulls. Its `AcrPull` role is scoped to ACR. It does not authenticate API callers or grant database access. The database connection value is a Container Apps secret. `DATABASE_URL` obtains that value through `secretRef`.

```mermaid
flowchart LR
    client[Client from allowed source] -->|HTTPS| ingress[External ingress with IP allow rule]
    subgraph azure[Azure: Canada Central]
        ingress --> app[Container App: FastAPI and SQLAlchemy]
        identity[User-assigned managed identity] -->|AcrPull at registry scope| acr[ACR Basic]
        acr -->|AMD64 image| app
        secret[Container Apps secret] -->|DATABASE_URL secretRef| app
        app --- profile[Consumption: 0.25 vCPU and 0.5 GiB]
        logs[No persistent log destination]
    end
    app -->|TLS database connection| neon[(Neon Free: AWS US East 2 Ohio)]
    migration[Local Python: Alembic with temporary environment] -->|Separate schema migration| neon
    local[Local Compose containers: stopped after verification]
```

The API and database use different providers and regions. This is a learning configuration. Review latency, data location, and transfer costs before wider use. No private cross-cloud network is claimed.

## Runtime configuration and unchanged local files

The inspected configuration is in [`backend/app/core/config.py`](../../backend/app/core/config.py). `Settings()` reads `database_url`. It can load `backend/.env`. Runtime environment variables take precedence over dotenv values. The default name matching accepts `DATABASE_URL`. No custom source precedence is configured.

The settings object is created when the module is imported. Set the environment before starting Alembic or the API. Changing a shell variable does not change an existing Python process.

| Execution context | Source of `DATABASE_URL` | Database target |
| --- | --- | --- |
| Local Python, usual development | Runtime variable, or `backend/.env` when no override exists | Host-accessible local PostgreSQL |
| Local Python, cloud migration | Temporary exported runtime variable | Neon |
| Local Docker Compose | Compose injects `CONTAINER_DATABASE_URL` as `DATABASE_URL` | Compose service `db` |
| Azure Container Apps | Secret reference injects the runtime variable | Neon |

The root `.env` is input for Compose interpolation. It is not the application's host-side dotenv file. Compose explicitly sets the API variable. Exporting a host `DATABASE_URL` therefore does not replace this Compose mapping.

Local `.env` files did not require changes. The temporary host override selected Neon for Alembic. The cloud secret selected Neon for Azure. Local development settings stayed available for later use. The Docker build excludes `.env` and `.env.*`. See [Pydantic Settings source priority](https://docs.pydantic.dev/latest/concepts/pydantic_settings/#field-value-priority).

## Completed Neon database setup

1. Create a Neon project on the **Free** plan.
2. Select **AWS US East 2 (Ohio)**, region code `aws-us-east-2`.
3. Create the application database in the selected branch.
4. Select the database owner role for the initial connection.
5. Obtain the connection details privately from the Neon console.
6. Prepare a SQLAlchemy-compatible value for Psycopg.
7. Retain the required TLS connection options.

No connection string is shown here. Use the `postgresql+psycopg` driver scheme. Do not paste a full `psql` command into the hidden prompt. Do not omit TLS options. Choose the correct database and branch before applying migrations. A direct endpoint is suitable for the schema migration workflow. The task record does not identify whether the deployed API uses a direct or pooled endpoint.

The database owner role was used for this deployment. A dedicated application role with limited permissions remains future work. See [Neon regions](https://neon.com/docs/introduction/regions), [database creation](https://neon.com/docs/manage/databases), and [connection guidance](https://neon.com/docs/connect/connect-from-any-app).

### 1. Load the temporary database value

Use a terminal with input echo disabled by Python's `getpass`:

```bash
DATABASE_URL="$(python3 -c 'import getpass; print(getpass.getpass("Neon database value (hidden): "))')"
export DATABASE_URL
```

Paste the private value only at the hidden prompt. Do not put it in a shell assignment or command argument. Abort if Python warns that it cannot hide input. Stop if the prompt fails or the value is empty. The entered value is not part of shell history. Exporting it makes it available to child processes. It remains sensitive process environment data.

Do not use `echo`, `printenv`, or `env` to inspect this variable. Do not print the settings object.

### 2. Apply the schema from local Python

```bash
cd backend
python -m alembic upgrade head
python -m alembic current
cd ..
```

Use `python` from the prepared local environment. `upgrade head` applies pending migrations. `current` reads the database revision. These commands use the temporary runtime value instead of the local dotenv value.

Expected revision:

```text
7842ab6a58de (head)
```

This migration creates `assets`. Alembic also tracks the revision in `alembic_version`. It does not copy data from local PostgreSQL. No local-to-cloud data migration is claimed.

`backend/alembic/env.py` uses the application settings. It replaces the placeholder in `alembic.ini`. Container startup only starts Uvicorn. It does not run Alembic.

## Completed preparation: reproduction commands

These commands describe recorded preparation. They were not run for this documentation change.

### 1. Register the application provider

```bash
az provider register \
  --namespace Microsoft.App \
  --wait
```

This enables the Container Apps resource provider in the active subscription.

### 2. Register the monitoring provider

```bash
az provider register \
  --namespace Microsoft.OperationalInsights \
  --wait
```

This registers the provider used for Log Analytics resources. Registration does not create a workspace.

### 3. Register the identity provider

```bash
az provider register \
  --namespace Microsoft.ManagedIdentity \
  --wait
```

This enables managed identity resources. It does not create an identity or assign registry access.

For each registration, `--namespace` selects the provider. `--wait` waits for registration to finish.

### 4. Install or update the extension

```bash
az extension add \
  --name containerapp \
  --upgrade
```

`--name` selects the extension. `--upgrade` updates an existing installation. This command does not pin a version.

The task record states that the installed extension was a preview version. Its exact version was not supplied. Do not invent it. Production environments should evaluate supported CLI and extension versions. Pin the chosen versions in controlled tooling. Do not assume that repeating an upgrade command gives the original version.

### 5. Verify registration

```bash
az provider list \
  --query "[?namespace=='Microsoft.App' || namespace=='Microsoft.OperationalInsights' || namespace=='Microsoft.ManagedIdentity'].{Provider:namespace,Status:registrationState}" \
  -o table
```

Expected sanitized output:

```text
Provider                       Status
-----------------------------  ----------
Microsoft.App                  Registered
Microsoft.OperationalInsights  Registered
Microsoft.ManagedIdentity      Registered
```

The query filters the providers and selects their status. Row order can differ.

### 6. Verify the extension

```bash
az extension show \
  --name containerapp \
  --query "{Name:name,Version:version}" \
  -o table
```

Expect name `containerapp` and the installed version. Record that actual version privately. This check does not verify an application deployment.

## Completed deployment configuration

| Setting | Recorded configuration |
| --- | --- |
| Azure region | Canada Central |
| Environment example name | `cae-cloudlab-dev` |
| App example name | `ca-cloud-asset-tracker-dev` |
| Environment type | Workload profiles |
| Workload profile | Consumption |
| Persistent log destination | None |
| CPU | 0.25 vCPU |
| Memory | 0.5 GiB; API configuration uses `0.5Gi` |
| Minimum replicas | 0 |
| Maximum replicas | 1 |
| Target port | 8000 |
| Registry authentication | User-assigned managed identity |
| Database | Neon Free, AWS US East 2 (Ohio) |
| Initial ingress | Internal |
| Final ingress | External HTTPS with an IP allow rule |

The small allocation supports the learning workload. It does not establish capacity or availability. A maximum of one replica does not provide application redundancy. Configured scale limits and measured scaling behavior are different results.

## Completed Azure deployment: reproduction commands

Keep the following commands in the same shell session. The `DATABASE_URL` value must still be exported. Use placeholders for private values. Do not copy outputs with identifiers into this repository.

### 1. Set reusable resource labels

```bash
export RESOURCE_GROUP=rg-cloudlab-dev
export LOCATION=canadacentral
export ENVIRONMENT_NAME=cae-cloudlab-dev
export APP_NAME=ca-cloud-asset-tracker-dev
export IDENTITY_NAME=id-cloudlab-acr-pull
export ACR_NAME='<registry-name>'
```

These labels are examples. Replace the registry placeholder privately. Confirm the active subscription before resource creation.

### 2. Create the environment

```bash
az containerapp env create \
  --name "$ENVIRONMENT_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --enable-workload-profiles true \
  --logs-destination none \
  --output none
```

`--enable-workload-profiles true` selects a workload profiles environment. The built-in Consumption profile supports this app. `--logs-destination none` avoids configuring a persistent log destination. It does not create a Log Analytics workspace. `--output none` suppresses normal result output.

```bash
az containerapp env show \
  --name "$ENVIRONMENT_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --query '{State:properties.provisioningState,LogDestination:properties.appLogsConfiguration.destination,Profiles:properties.workloadProfiles[].workloadProfileType}' \
  --output json
```

Expected shape:

```json
{"State":"Succeeded","LogDestination":"none","Profiles":["Consumption"]}
```

Inspect the configured destination if the CLI omits an unset field. Do not infer a logging destination from missing output. See [environment CLI options](https://learn.microsoft.com/en-us/cli/azure/containerapp/env) and [log destinations](https://learn.microsoft.com/en-us/azure/container-apps/log-options).

### 3. Create the user-assigned identity

```bash
az identity create \
  --name "$IDENTITY_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --output none
```

The identity has its own lifecycle. Creating it before the app permits registry access to be assigned before the first image pull.

Capture required identifiers without printing them:

```bash
export IDENTITY_ID="$(az identity show \
  --name "$IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" \
  --query id --output tsv)"
IDENTITY_PRINCIPAL_ID="$(az identity show \
  --name "$IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" \
  --query principalId --output tsv)"
ACR_ID="$(az acr show --name "$ACR_NAME" --query id --output tsv)"
export LOGIN_SERVER="$(az acr show \
  --name "$ACR_NAME" --query loginServer --output tsv)"
export ENVIRONMENT_ID="$(az containerapp env show \
  --name "$ENVIRONMENT_NAME" --resource-group "$RESOURCE_GROUP" \
  --query id --output tsv)"
```

Stop if any lookup fails or returns an empty value. Do not print these variables in shared output.

### 4. Assign registry pull permission

```bash
az role assignment create \
  --assignee-object-id "$IDENTITY_PRINCIPAL_ID" \
  --assignee-principal-type ServicePrincipal \
  --role AcrPull \
  --scope "$ACR_ID" \
  --output none
```

`--assignee-object-id` selects the identity's principal. `--assignee-principal-type` declares its directory object type. `--scope` limits the grant to this registry. No subscription-wide pull role is required.

```bash
az role assignment list \
  --assignee "$IDENTITY_PRINCIPAL_ID" \
  --scope "$ACR_ID" \
  --query "length([?roleDefinitionName=='AcrPull']) > \`0\`" \
  --output tsv
```

Expected result: `true`. Role propagation can take time. This procedure assumes a registry using standard RBAC permissions. Check the role model if repository ABAC permissions are enabled. Confirm that ACR permits ARM-audience authentication tokens for the managed identity workflow. See [managed identity image pulls](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull).

### 5. Generate a restricted temporary deployment document

Do not pass the database secret as a CLI argument. Generate JSON from process environment data. JSON is compatible with the YAML input used here. Python performs the escaping. No YAML package is required.

```bash
DEPLOY_OLD_UMASK="$(umask)"
umask 077
export DEPLOY_TMP_DIR="$(mktemp -d)"
export DEPLOY_CONFIG="$DEPLOY_TMP_DIR/containerapp.yaml"
trap 'rm -f -- "$DEPLOY_CONFIG"; rmdir -- "$DEPLOY_TMP_DIR"; umask "$DEPLOY_OLD_UMASK"' EXIT

python3 - <<'PYCONFIG'
import json
import os

required = (
    "DATABASE_URL", "IDENTITY_ID", "ENVIRONMENT_ID",
    "LOGIN_SERVER", "APP_NAME", "LOCATION", "DEPLOY_CONFIG",
)
if any(not os.environ.get(name) for name in required):
    raise SystemExit("Required deployment input is missing.")

identity_id = os.environ["IDENTITY_ID"]
document = {
    "name": os.environ["APP_NAME"],
    "location": os.environ["LOCATION"],
    "identity": {
        "type": "UserAssigned",
        "userAssignedIdentities": {identity_id: {}},
    },
    "properties": {
        "environmentId": os.environ["ENVIRONMENT_ID"],
        "workloadProfileName": "Consumption",
        "configuration": {
            "ingress": {
                "external": False,
                "targetPort": 8000,
                "transport": "auto",
                "allowInsecure": False,
            },
            "registries": [{
                "server": os.environ["LOGIN_SERVER"],
                "identity": identity_id,
            }],
            "secrets": [{
                "name": "database-url",
                "value": os.environ["DATABASE_URL"],
            }],
        },
        "template": {
            "containers": [{
                "name": "api",
                "image": os.environ["LOGIN_SERVER"] + "/cloud-asset-tracker:0.1.0",
                "env": [{"name": "DATABASE_URL", "secretRef": "database-url"}],
                "resources": {"cpu": 0.25, "memory": "0.5Gi"},
            }],
            "scale": {"minReplicas": 0, "maxReplicas": 1},
        },
    },
}
fd = os.open(os.environ["DEPLOY_CONFIG"], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as stream:
    json.dump(document, stream)
print("Temporary deployment document created; values hidden.")
PYCONFIG
```

Use a fresh dedicated shell for this workflow. Stop if temporary directory creation or document generation fails. The directory uses restricted access. The file uses mode `0600`. Only its owner can read or write it through normal file permissions. The file still contains plaintext secret data. It is not encrypted. Keep it outside the repository. Do not open, print, upload, or commit it.

The image tag is the Chapter 03 example. Use the verified release tag or digest for a later deployment. The identity is attached to the app and selected for registry authentication. The secret is created in `configuration.secrets`. The container receives its value through `secretRef`. The initial `external: false` setting limits ingress to the Container Apps environment. It does not create a private endpoint for the whole environment.

See the [Container Apps deployment schema](https://learn.microsoft.com/en-us/azure/container-apps/azure-resource-manager-api-spec) and [secret configuration](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets).

### 6. Deploy with internal ingress

```bash
az containerapp create \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --yaml "$DEPLOY_CONFIG" \
  --output none
```

`--yaml` loads the temporary document. Do not enable CLI debug logging. Keep the document until the command finishes. Delete it after success. Also delete it before investigating a failure outside this shell.

```bash
rm -f -- "$DEPLOY_CONFIG"
rmdir -- "$DEPLOY_TMP_DIR"
umask "$DEPLOY_OLD_UMASK"
trap - EXIT
unset DEPLOY_CONFIG DEPLOY_TMP_DIR DEPLOY_OLD_UMASK
```

File deletion reduces exposure. It does not guarantee forensic erasure from the storage device.

Check initial ingress before external exposure:

```bash
az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query '{State:properties.provisioningState,External:properties.configuration.ingress.external,Port:properties.configuration.ingress.targetPort}' \
  --output json
```

Expected values: `Succeeded`, `false`, and `8000`. Public client requests are not expected to work at this stage.

### 7. Configure the IP restriction before external ingress

Determine the intended client's public egress range privately. Do not use a local LAN address. Keep the actual public address out of this handbook.

```bash
ALLOWED_SOURCE_CIDR='<allowed-public-egress-cidr>'
az containerapp ingress access-restriction set \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --rule-name operator-only \
  --ip-address "$ALLOWED_SOURCE_CIDR" \
  --action Allow \
  --output none
```

`--ip-address` accepts IPv4 CIDR notation. Use a single-client `/32` range when appropriate. `--action Allow` permits matching sources. With allow rules present, other sources are denied. All rules must use the same action. No restriction rules means no IP filtering. See [IP restriction behavior](https://learn.microsoft.com/en-us/azure/container-apps/ip-restrictions).

Check the rule without printing the address:

```bash
az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query "length(properties.configuration.ingress.ipSecurityRestrictions[?name=='operator-only' && action=='Allow']) > \`0\`" \
  --output tsv
```

Expected result: `true`. Verify the exact permitted range privately in the portal. Do not enable external ingress if the rule or range is incorrect.

### 8. Enable external HTTPS ingress

```bash
az containerapp ingress enable \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --type external \
  --target-port 8000 \
  --transport auto \
  --allow-insecure false \
  --output none
```

`--type external` makes ingress externally reachable subject to the IP rule. `--target-port` matches Uvicorn. `--allow-insecure false` disables insecure ingress access. Use HTTPS for verification. TLS terminates at platform ingress. This does not add TLS configuration to Uvicorn. See [ingress CLI options](https://learn.microsoft.com/en-us/cli/azure/containerapp/ingress).

Recheck the allow rule after this change. The intended sequence avoids a period of unrestricted external ingress.

## Deployment and secret reference verification

Inspect selected metadata only:

```bash
az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query '{State:properties.provisioningState,External:properties.configuration.ingress.external,AllowInsecure:properties.configuration.ingress.allowInsecure,Port:properties.configuration.ingress.targetPort,Profile:properties.workloadProfileName,CPU:properties.template.containers[0].resources.cpu,Memory:properties.template.containers[0].resources.memory,Scale:properties.template.scale}' \
  --output json
```

Expected fields include `Succeeded`, `true`, `false`, `8000`, `Consumption`, `0.25`, and `0.5Gi`. Scale limits must be `minReplicas: 0` and `maxReplicas: 1`. These checks verify settings, not measured scaling.

```bash
az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query "properties.template.containers[0].env[?name=='DATABASE_URL'].{Name:name,SecretRef:secretRef}" \
  --output json
```

Expected sanitized output:

```json
[{"Name":"DATABASE_URL","SecretRef":"database-url"}]
```

```bash
az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query "contains(properties.configuration.secrets[].name, 'database-url')" \
  --output tsv
```

Expected result: `true`. Secret presence and a reference do not prove that the value is correct. The successful database-backed API requests provide the functional check. Do not retrieve secret values or dump the full configuration.

## Successful API and persistence checks

Capture the app hostname without printing it:

```bash
APP_HOST="$(az containerapp show \
  --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" \
  --query properties.configuration.ingress.fqdn --output tsv)"
```

Stop if the lookup fails or returns an empty value. Run requests from the permitted source. Do not save the actual hostname in documentation.

### 1. Verify application health

```bash
curl --fail-with-body --silent --show-error \
  --write-out '\nHTTP %{http_code}\n' \
  "https://$APP_HOST/health"
```

Expected response:

```text
{"status":"healthy"}
HTTP 200
```

This endpoint is static. It does not test PostgreSQL.

### 2. Read the asset table

```bash
curl --fail-with-body --silent --show-error \
  --write-out '\nHTTP %{http_code}\n' \
  "https://$APP_HOST/assets"
```

Expect HTTP `200` and a JSON array. A new empty table returns `[]`. Existing records are also valid.

### 3. Create synthetic data

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"name":"cloud-persistence-check","environment":"azure-dev","migration_status":"not_started"}' \
  --write-out '\nHTTP %{http_code}\n' \
  "https://$APP_HOST/assets"
```

Expected sanitized example:

```text
{"id":1,"name":"cloud-persistence-check","environment":"azure-dev","migration_status":"not_started","created_at":"2026-01-01T12:00:00Z"}
HTTP 201
```

Generated IDs and timestamps vary. Record the returned ID privately. Repeating this request creates another asset. There is no delete endpoint.

### 4. Verify persistence

Repeat `GET /assets`. Find the returned record by its ID and fields. The endpoint has no explicit sort order. A later independent request that returns the record verifies the committed database write.

Persistence verification is complete per the task record. The exact record values are not published. This check does not prove backup recovery, replica restart recovery, or scale-to-zero behavior.

### 5. Stop local infrastructure

From the repository root:

```bash
docker compose down
unset DATABASE_URL
docker compose ps
```

`down` removes local Compose containers and its network. It retains the named database volume. Do not add `--volumes`. `unset` removes the temporary database value from this shell and future child processes. It does not alter local `.env` files, existing process environments, or the cloud secret.

Expect `docker compose ps` to show no running project services.

Verify that the temporary value is absent without printing it:

```bash
python3 -c 'import os; print("DATABASE_URL absent:", "DATABASE_URL" not in os.environ)'
```

Expected result: `DATABASE_URL absent: True`.

### 6. Verify cloud independence

Repeat the HTTPS `GET /health` and `GET /assets` commands after local shutdown. Expect HTTP `200`. Verify that the previously created asset is still present.

The task record confirms a successful cloud request after local infrastructure shutdown. This establishes that the deployed API does not depend on the local Compose services. The cloud secret remains available after the host variable is removed.

Remove other temporary shell values when finished:

```bash
unset APP_HOST ALLOWED_SOURCE_CIDR IDENTITY_PRINCIPAL_ID ACR_ID
unset IDENTITY_ID ENVIRONMENT_ID LOGIN_SERVER ACR_NAME
unset APP_NAME ENVIRONMENT_NAME IDENTITY_NAME RESOURCE_GROUP LOCATION
```

## Troubleshooting

| Symptom | Check and action |
| --- | --- |
| Alembic connects to the local database | Set the runtime value before starting Python; check the working directory |
| Alembic cannot find its configuration | Run the host command from `backend` |
| SQLAlchemy cannot load the driver | Use the Psycopg scheme and the prepared dependency environment |
| Database authentication or TLS failure | Check the private Neon role, database, branch, endpoint, and TLS options |
| `assets` does not exist | Apply `alembic upgrade head` to the intended cloud database |
| Image pull is denied | Check identity attachment, registry selection, scoped `AcrPull`, token policy, and role propagation |
| Deployment document is rejected | Check the installed CLI version, current schema, required inputs, and generated JSON structure without printing secrets |
| Initial app is unreachable externally | Internal ingress is intentional until the allow rule is ready |
| External request returns `403` | Check the current public egress range, VPN, proxy, and allow rule |
| Health works but assets fail | Health is static; check the secret reference, schema, and database connectivity |
| First request is slow | Check container startup and database wake-up; cold starts remain possible |
| Logs are unavailable after the event | No persistent destination is configured; live streaming is not retained history |
| Local Python still targets Neon later | Remove the temporary override; restart any process that loaded settings earlier |

Do not remove the IP restriction to diagnose an access failure. Correct the permitted range privately. Review any error output before sharing it. Database and CLI errors can contain sensitive details.

## Security considerations and remaining limitations

- The API has no application-level authentication or authorization. Any permitted source can read and create assets.
- IP restrictions provide temporary network protection. They do not identify a user. Shared egress addresses and changing client addresses limit this control.
- The database connection uses owner credentials. Create a dedicated role with limited permissions before wider use. Keep schema migration privileges separate.
- The temporary deployment file contains plaintext credentials. Restricted permissions and prompt-based input reduce exposure. They do not replace a secret management lifecycle.
- ACR access uses managed identity. Database access still uses a stored secret. Azure Key Vault integration remains future work.
- No persistent centralized logging is configured. Investigation and audit evidence are limited.
- The app is not production-ready. Use synthetic data. Review access control, secret rotation, backups, recovery, and monitoring before broader use.
- Infrastructure is not yet managed by Terraform. The manual workflow does not provide automated drift detection or a complete infrastructure lifecycle.

## Cost considerations

The Neon database was provisioned on the Free plan. This describes the selected plan, not unlimited service or a permanent pricing guarantee. Review [Neon pricing and limits](https://neon.com/pricing) before changing usage or plans.

The app uses Consumption compute with a minimum of zero replicas. Actual scale-to-zero behavior and actual costs have not yet been verified. Cold starts and Neon compute wake-up can affect latency. A maximum of one replica limits capacity but does not cap total spending.

ACR Basic continues to incur recurring charges. Cross-region and cross-cloud traffic can add latency and transfer costs. No persistent log destination avoids that configured ingestion path, but it does not prove a zero monitoring or platform bill. Review [Container Apps pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/) and [ACR pricing](https://azure.microsoft.com/en-us/pricing/details/container-registry/).

Budget alerts do not stop resources or prevent charges. Measure idle behavior and review actual billing before claiming a cost result.

## Completion checklist

Completed per the task record:

- [x] Neon Free database provisioned in AWS US East 2 (Ohio).
- [x] Database created and Alembic schema applied.
- [x] Temporary runtime database value entered through a hidden prompt.
- [x] Local dotenv files preserved.
- [x] Consumption environment created with no persistent log destination.
- [x] User-assigned identity created with registry-scoped `AcrPull`.
- [x] Temporary restricted deployment configuration used.
- [x] Secret created and `DATABASE_URL` secret reference verified.
- [x] CPU, memory, and replica limits configured.
- [x] Internal ingress used before the IP restriction and external HTTPS change.
- [x] `GET /health`, `GET /assets`, and `POST /assets` succeeded.
- [x] Stored asset returned in a later request.
- [x] Local containers stopped and temporary `DATABASE_URL` removed.
- [x] Cloud API request succeeded after local shutdown.

Remaining work:

- [ ] Add application-level access control.
- [ ] Replace owner credentials with a dedicated application role.
- [ ] Replace temporary IP protection with a reviewed access design.
- [ ] Add persistent centralized logging and operational monitoring.
- [ ] Measure scale-to-zero behavior and actual costs.
- [ ] Manage infrastructure with Terraform.
- [ ] Document backups, restore tests, and migration rollback.

## Official references

- [Container Apps overview](https://learn.microsoft.com/en-us/azure/container-apps/overview)
- [Environment workload profiles](https://learn.microsoft.com/en-us/azure/container-apps/workload-profiles-overview)
- [Revisions](https://learn.microsoft.com/en-us/azure/container-apps/revisions)
- [User-assigned identity CLI](https://learn.microsoft.com/en-us/cli/azure/identity)
- [Azure role assignment CLI](https://learn.microsoft.com/en-us/cli/azure/role/assignment)
- [IP access restriction CLI](https://learn.microsoft.com/en-us/cli/azure/containerapp/ingress/access-restriction)
