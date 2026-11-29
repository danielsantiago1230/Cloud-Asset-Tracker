# 04 — Azure Container Apps

[Handbook index](README.md) · [Previous: ACR](03-azure-container-registry.md)

## Objective and status

Prepare a managed runtime for the API image. Define the proposed deployment before creating application resources.

**Status: IN PROGRESS.** Provider registration and extension installation are complete per the project task record. No Container Apps environment, application deployment, public URL, or cloud database success is claimed here.

## Prerequisites

Complete the Azure setup and image upload chapters. Use an account with provider registration permissions. Review tooling versions before use. A cloud-accessible PostgreSQL database is still required for a working deployed API.

## Concepts

Azure Container Apps runs container workloads without requiring the developer to manage a Kubernetes cluster.

An environment is a boundary for related container apps. It provides shared networking and related platform settings. An environment does not replace the database.

A revision is an immutable snapshot of revision-scoped application configuration. A new image or revision-scoped configuration change creates a revision. Traffic can be directed to selected revisions.

A replica is a running instance of a revision. Consumption compute charges depend on applicable resource usage and pricing rules. Scale-to-zero allows the replica count to reach zero when the configured rules permit it. A later request can cause a cold start while a replica starts. This can increase response time. See [Container Apps scaling](https://learn.microsoft.com/en-us/azure/container-apps/scale-app).

Ingress controls how traffic reaches the app. Target port `8000` must match Uvicorn. External ingress would expose the current API unless access controls are added. The ingress exposure decision remains unresolved.

A managed identity is an Azure-managed service identity. It lets supported services authenticate without a stored shared password. Image pull permissions do not grant API access or PostgreSQL access.

Runtime environment variables configure the container. Secret references let an environment variable obtain a secret value without embedding it in the image. The API requires `DATABASE_URL`. Keep its credential-bearing value private. A secret change can require a revision restart or a new revision to reach running containers. See [Container Apps secrets](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets).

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

## Planned deployment configuration

Every value in this table is planned. None is a resource creation result.

| Setting | Planned value |
| --- | --- |
| Region | Canada Central |
| Environment | `cae-cloudlab-dev` |
| Container App | `ca-cloud-asset-tracker-dev` |
| Workload | Consumption |
| CPU | 0.25 vCPU |
| Memory | 0.5 GiB |
| Minimum replicas | 0 |
| Maximum replicas | 1 |
| Target port | 8000 |
| Registry authentication | Managed identity |

The small allocation limits initial resource use. It still needs workload testing. A minimum of zero permits idle scale-down with suitable rules. A maximum of one limits capacity and does not provide application redundancy. Limits apply per revision. Multiple active revisions can change total replica usage.

HTTP scaling rules, revision mode, probes, ingress exposure, and logging configuration remain to be selected. The static `/health` endpoint cannot prove database readiness.

## Planned registry identity

Select a managed identity type before deployment. A user-assigned identity can exist before the app. A system-assigned identity follows the app lifecycle. The identity choice is not yet implemented.

For a standard RBAC registry, grant the selected pull identity `AcrPull` at the registry scope. Check the registry permission mode first. ABAC-enabled registries require corresponding repository permissions. Confirm Container Apps support for the selected configuration. Confirm that the registry allows ARM-audience authentication tokens, as required by the managed identity pull workflow. Do not enable the shared administrator account.

Follow [Microsoft's managed identity image pull procedure](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull) when the deployment design is approved. Role assignment and application creation commands remain outside this recorded preparation.

## Outstanding database dependency

PostgreSQL currently runs locally in Docker Compose. The hostname `db` exists only on the local Compose network. A cloud app cannot use that service name to reach the local database. Do not expose the local PostgreSQL port as a shortcut.

A cloud-accessible PostgreSQL service is required. Neon PostgreSQL is being considered for the initial low-cost database. Azure Database for PostgreSQL Flexible Server is planned for a future migration exercise. Neither service has been provisioned.

Before deployment, resolve these items:

- Select the database service and region.
- Review network access and required TLS settings.
- Create separate application and migration permissions.
- Store the runtime connection value as a secret.
- Define a separate Alembic execution step with secure database access.
- Verify schema revision, backups, restore procedures, and connection limits.
- Review data location, service limits, and current pricing.

No database hostname, credential, or usable cloud connection string is available yet.

## Planned architecture

Solid labels identify the recorded ACR resource. Dashed connections and planned groups show future work.

```mermaid
flowchart LR
    acr[ACR Basic: deployed per task record]
    subgraph planned[PLANNED: Canada Central Container Apps]
        identity[Managed identity: not created]
        subgraph environment[cae-cloudlab-dev: not created]
            app[ca-cloud-asset-tracker-dev: not deployed]
        end
        secret[Runtime DATABASE_URL secret: not configured]
    end
    identity -. planned authorized image pull .-> acr
    acr -. planned image delivery .-> app
    secret -. planned secret reference .-> app
    client[Client: ingress decision pending] -. planned ingress .-> app
    app -. planned secure database connection .-> db[(Cloud PostgreSQL: not provisioned)]
```

## Troubleshooting preparation and future deployment

| Symptom | Action |
| --- | --- |
| Provider is still registering | Wait for completion; verify the active subscription |
| Registration is denied | Check subscription permissions |
| Extension is unavailable | Check CLI compatibility, network access, and extension state |
| Command flags differ | Check installed versions and current official CLI help |
| Future image pull is denied | Check identity selection, registry roles, token setting, and network reachability |
| Future API starts but asset queries fail | Check the cloud database, TLS, secret reference, and migration status |
| Future first request is slow | Check cold starts, image size, startup work, and scaling settings |

The future faults above are diagnostic guidance. They are not errors observed in a completed deployment.

## Security and cost

Do not present the current API as production-ready. Add suitable access control before public use. Use synthetic data during the lab. A managed identity for ACR does not add authentication to FastAPI.

Keep database values out of command history, images, logs, and documentation. Plan restricted database access, TLS, backups, and limited application permissions. Azure Key Vault integration remains future work.

Scale-to-zero does not guarantee a zero bill. ACR continues to incur recurring charges. Database, logs, requests, network transfer, and other resources can add costs. Review [Container Apps pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/) and [Azure PostgreSQL pricing](https://azure.microsoft.com/en-us/pricing/details/postgresql/flexible-server/). Review the selected database provider's current terms before provisioning.

## Completion checklist

Preparation checks:

- [ ] The three providers report `Registered`.
- [ ] The extension name and actual version are recorded privately.
- [ ] Preview tooling risks are reviewed.

Outstanding deployment checks:

- [ ] A cloud database is selected and provisioned.
- [ ] Network access, TLS, and secret handling are verified.
- [ ] A managed identity and image pull permissions are configured.
- [ ] Ingress and API access controls are defined.
- [ ] Scaling, probes, and revision behavior are defined.
- [ ] Alembic migrations are applied through a separate controlled step.
- [ ] Deployment and database-backed API behavior are verified.
- [ ] Logs, backups, rollback, and costs are reviewed.

These outstanding checks remain open. This chapter will need deployment commands and observed results after those decisions and work are complete.

## Official references

- [Container Apps overview](https://learn.microsoft.com/en-us/azure/container-apps/overview)
- [Environments](https://learn.microsoft.com/en-us/azure/container-apps/environment)
- [Revisions](https://learn.microsoft.com/en-us/azure/container-apps/revisions)
- [Ingress](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview)
- [Managed identities](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity)
- [Azure CLI containerapp extension](https://learn.microsoft.com/en-us/cli/azure/containerapp)
