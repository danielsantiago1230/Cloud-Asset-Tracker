# Azure Cloud Engineering Handbook

## Purpose

Use this handbook to reproduce the development environment. Use it to understand the architecture and find common faults.

The prose uses short sentences based on ASD-STE100 principles. It has not been checked against the official rules and dictionary. Technical names and command syntax retain their required form.

## Evidence and command use

The repository files describe the local implementation. The project task record supplies the Azure completion status. Azure resources were not inspected for this documentation change. No installation, build, migration, or deployment command was run.

All outputs below are sanitized examples or acceptance targets. They are not results from this documentation session. Replace angle-bracket placeholders before use. Do not paste those placeholders directly into a shell. Keep real identifiers and command outputs private.

Run local commands from the repository root. Azure CLI commands use the active subscription. Review that subscription before each resource change. Creation commands are reproduction instructions. They can create charges.

## Current architecture

FastAPI provides the API. SQLAlchemy uses Psycopg to connect to PostgreSQL 17. Alembic manages the schema. Docker Compose connects the API and database on a shared network. A named volume stores database data.

Azure Container Registry (ACR) stores the application image. The task record reports successful provisioning and image verification. Azure Container Apps preparation is complete. Application deployment remains planned. No cloud database has been provisioned.

```mermaid
flowchart LR
    subgraph local[Implemented local environment]
        api[FastAPI and SQLAlchemy] --> db[(PostgreSQL 17)]
        db --> vol[(Named volume)]
        build[Docker image build]
    end
    build --> acr[ACR: complete per task record]
    acr -. planned image pull .-> app[Container Apps: planned]
    app -. planned connection .-> cloud[(Cloud PostgreSQL: not provisioned)]
```

## Chapters and status

| Chapter | Scope | Status |
| --- | --- | --- |
| [01 — Azure environment setup](01-azure-environment-setup.md) | CLI, identity, subscription, resource group, budgets | Setup recorded; budget setup is recommended |
| [02 — Docker containerization](02-docker-containerization.md) | Build, Compose, database, migrations | Implemented in repository |
| [03 — Azure Container Registry](03-azure-container-registry.md) | Registry creation, authentication, image upload | Complete per task record |
| [04 — Azure Container Apps](04-azure-container-apps.md) | Preparation and deployment design | IN PROGRESS; no application deployment |

## Security boundary

The API has no authentication or authorization. Anyone who can reach it can read and create assets. The local ports bind to loopback. This development setup is not production-ready. Use synthetic data only.

Do not store passwords, tokens, connection strings with credentials, or personal identifiers in documentation. Keep runtime secrets outside the image. Review access controls before external ingress.

## Future chapters

| Topic | Planned result |
| --- | --- |
| Cloud PostgreSQL | Select a service and document secure connectivity, backups, and costs |
| Terraform and Infrastructure as Code | Define repeatable infrastructure |
| Azure DevOps CI/CD pipelines | Automate continuous integration and continuous delivery |
| Managed identities and Azure Key Vault | Control service access and secret retrieval |
| Database migration | Move schema and data with validation and rollback |
| Azure Monitor and Application Insights | Collect logs, metrics, and application telemetry |
| Enterprise cloud migration simulation | Test a migration with synthetic systems and data |

Create each chapter when its scope and evidence are available. Record completed steps separately from proposed work.
