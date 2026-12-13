# Azure Cloud Engineering Handbook

## Purpose

Use this handbook to reproduce the development environment. Use it to understand the architecture and find common faults.

The prose uses short sentences based on ASD-STE100 principles. It has not been checked against the official rules and dictionary. Technical names and command syntax retain their required form.

## Evidence and command use

The repository files describe the local implementation. The project task record supplies the Azure completion status. Milestone 6 status includes the user's latest verified results: a reviewed ingress update, restored access, persisted outputs, and a final plan with no changes. Public Terraform files supply configuration evidence. Azure resources and state were not inspected for this documentation change. No installation, build, migration, or deployment command was run.

All outputs below are sanitized examples or acceptance targets. They are not results from this documentation session. Replace angle-bracket placeholders before use. Do not paste those placeholders directly into a shell. Keep real identifiers and command outputs private.

Run local commands from the repository root. Azure CLI commands use the active subscription. Review that subscription before each resource change. Creation commands are reproduction instructions. They can create charges.

## Current architecture

FastAPI provides the API. SQLAlchemy uses Psycopg to connect to PostgreSQL 17. Alembic manages the schema. Docker Compose connects the API and database on a shared network. A named volume stores database data.

Azure Container Registry (ACR) stores the application image. Azure Container Apps runs the API in Canada Central. Neon PostgreSQL stores cloud data on the Free plan in AWS US East 2 (Ohio). A user-assigned managed identity permits ACR image pulls. A Container Apps secret supplies `DATABASE_URL`. External HTTPS ingress has an IP allow rule.

The task record reports successful deployment and database migrations. Health, asset reads, asset creation, and persistence checks succeeded. A cloud API request also succeeded after local Docker shutdown. These results were not independently repeated for this documentation update.

```mermaid
flowchart LR
    subgraph local[Implemented local environment]
        api[FastAPI and SQLAlchemy] --> db[(PostgreSQL 17)]
        db --> vol[(Named volume)]
        build[Docker image build]
    end
    build --> acr[ACR: complete per task record]
    acr -->|Managed identity image pull| app[Container Apps: deployed in Canada Central]
    client[Allowed source] -->|HTTPS with IP restriction| app
    secret[Container Apps secret] -->|DATABASE_URL secretRef| app
    app -->|TLS| cloud[(Neon Free: AWS US East 2 Ohio)]
```

Terraform adopted six existing resources per the task record. A dedicated resource group holds Blob remote state. The backend has a separate lifecycle from the application resources.

```mermaid
flowchart LR
    cli[Developer: Terraform CLI] -->|Entra ID| backend[(Private state container: dedicated storage resource group)]
    cli -->|AzureRM| app[Six existing application resources]
```

## Chapters and status

| Chapter | Scope | Status |
| --- | --- | --- |
| [01 — Azure environment setup](01-azure-environment-setup.md) | CLI, identity, subscription, resource group, budgets | Setup recorded; budget setup is recommended |
| [02 — Docker containerization](02-docker-containerization.md) | Build, Compose, database, migrations | Implemented in repository |
| [03 — Azure Container Registry](03-azure-container-registry.md) | Registry creation, authentication, image upload | Complete per task record |
| [04 — Azure Container Apps](04-azure-container-apps.md) | Neon, migrations, identity, secrets, restricted ingress, API checks | Deployed and functionally verified per task record |
| [05 — Terraform Infrastructure as Code](05-terraform-infrastructure-as-code.md) | Adoption, parameterization, Blob backend, state security, migration | Milestone 6 complete per task record; ingress update applied, access restored, outputs persisted, and final plan has no changes |

## Security boundary

The API has no application-level authentication or authorization. Any permitted source can read and create assets. Local ports bind to loopback. Cloud ingress uses HTTPS and a temporary IP allow rule. The database uses owner credentials. This learning deployment is not production-ready. Use synthetic data only.

No persistent centralized logging is configured. Scale-to-zero behavior and actual costs remain unverified. Terraform manages the six existing Azure resources. Imported database credentials remain in remote state and can remain in historical versions. Automatic version expiration is not configured. Concurrent state locking has not been independently tested. Secret provisioning is external. The configuration cannot independently create a fully functional app without its database secret.

Do not store passwords, tokens, connection strings with credentials, or personal identifiers in documentation. Keep runtime secrets outside the image. Review access controls before broader use.

## Future chapters

| Topic | Planned result |
| --- | --- |
| Cloud PostgreSQL | Extend the Neon setup with dedicated roles, backups, recovery, and measured costs |
| Azure DevOps CI/CD pipelines | Next milestone: automate builds and deployments with workload identity federation |
| Managed identities and Azure Key Vault | Extend the implemented ACR identity pattern with Key Vault and secret rotation |
| Database migration | Extend completed schema migration work with data migration, rollback, and Azure PostgreSQL Flexible Server |
| Azure Monitor and Application Insights | Collect logs, metrics, and application telemetry |
| Enterprise cloud migration simulation | Test a migration with synthetic systems and data |

Create each chapter when its scope and evidence are available. Record completed steps separately from proposed work.
