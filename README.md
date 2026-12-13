# Cloud Asset Tracker

## Project overview

Cloud Asset Tracker is an independent personal learning and portfolio project. Its API records software assets, their hosting environments, and their migration status.

The local application provides a foundation for learning containerization, infrastructure provisioning, deployment automation, security, and cloud migration. The API is deployed to Azure Container Apps. Neon PostgreSQL provides cloud storage. The handbook records the completed deployment and its remaining limits.

## Project objectives

- Build a validated API with persistent storage.
- Package the application in a reproducible container image.
- Manage database schema changes with versioned migrations.
- Learn infrastructure as code and automated cloud deployment.
- Practice cloud identity, secret management, monitoring, migration, and cost optimization.

## Current implementation status

Implemented:

- `GET /health`, `GET /assets`, and `POST /assets` endpoints.
- PostgreSQL storage through SQLAlchemy and Psycopg.
- Pydantic request and response validation.
- Alembic migration to create the `assets` table.
- Environment-based database configuration.
- Docker Compose services with database readiness checks and persistent storage.
- A non-root application container configured for `linux/amd64` in Compose.
- Interactive Swagger API documentation at `/docs`.

The API supports creating and listing assets. It has no update or delete endpoints, authentication, or authorization. Migration status is a stored label; the API does not perform cloud migrations. No automated tests are implemented. ACR provisioning, image upload, and Container Apps deployment are complete per the project task record. Neon Free provides PostgreSQL in AWS US East 2 (Ohio). Database migrations and API checks succeeded. Persistence was verified. A cloud API request succeeded after local Docker shutdown. Milestone 6 is complete per the task record: Terraform adopted six existing Azure resources and migrated state to Azure Blob Storage. A reviewed apply updated the ingress IP restriction and restored access. Outputs are persisted in remote state. The final reported plan returned no changes. Azure DevOps CI/CD is the next milestone.

## Technology stack

| Component | Technology | Purpose |
| --- | --- | --- |
| Runtime | Python 3.14 | Application runtime; Docker uses `python:3.14-slim` |
| API | FastAPI and Uvicorn | HTTP routing, documentation, and server |
| Validation | Pydantic and pydantic-settings | Request validation and configuration |
| Database | PostgreSQL 17 | Persistent asset records |
| Data access | SQLAlchemy and Psycopg | Models, sessions, and database connections |
| Schema management | Alembic | Versioned database migrations |
| Containers | Docker and Docker Compose | Local application and database services |

Python dependencies are pinned in [`backend/requirements.txt`](backend/requirements.txt).

## Architecture

This diagram shows the current local setup. Compose creates a shared network with service-name resolution. Both published ports bind to the local loopback interface.

```mermaid
flowchart LR
    client[Local client or Swagger UI]
    operator[Developer: separate migration command]
    subgraph compose[Docker Compose network]
        api[api: FastAPI and SQLAlchemy - non-root]
        migration[Alembic: temporary api container]
        db[(db: PostgreSQL 17)]
        volume[(postgres_data volume)]
        api -->|db:5432| db
        migration -->|db:5432| db
        db --> volume
    end
    client -->|127.0.0.1:8000| api
    operator --> migration
    host[Optional host database tools] -->|127.0.0.1:5432| db
```

The cloud deployment uses Terraform to manage six existing Azure resources. A separate storage account holds remote state. This diagram summarizes the cloud management path; it complements the local runtime diagram above.

```mermaid
flowchart LR
    developer[Developer and Terraform CLI] -->|Entra ID| state[(Azure Blob remote state: separate resource group)]
    developer -->|AzureRM| resources[Application resource group: ACR, identity, AcrPull, environment, app]
    resources --> app[Container Apps API]
    app --> db[(Neon PostgreSQL)]
```

## Repository structure

```text
.
├── README.md
├── compose.yaml                 # API and PostgreSQL services
├── .env.example                 # Example PostgreSQL settings
├── infra/                       # Terraform configuration and sanitized examples
├── docs/azure-handbook/          # Azure deployment and Terraform handbook
└── backend/
    ├── .env.example             # Example host-side database URL
    ├── .dockerignore
    ├── Dockerfile
    ├── requirements.txt
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py               # Reads the application database URL
    │   └── versions/
    │       └── 7842ab6a58de_create_assets_table.py
    ├── app/
    │   ├── main.py              # Application and health endpoint
    │   ├── api/assets.py        # Asset endpoints
    │   ├── core/                # Settings and database sessions
    │   ├── models/              # SQLAlchemy models
    │   ├── schemas/             # Pydantic schemas
    │   └── services/            # Package placeholder
    └── tests/                   # Package placeholder; no tests implemented
```

## Local development prerequisites

- Git to obtain the repository.
- Docker Engine or Docker Desktop with Docker Compose v2.
- Available local ports `8000` and `5432`.
- Support for `linux/amd64` containers. ARM hosts need emulation for the API image.
- `curl` for the API examples, or a browser for Swagger UI.

The Compose workflow does not require Python or PostgreSQL on the host. Running Python tools directly on the host requires Python 3.14 and the dependencies in `backend/requirements.txt`.

## Environment variable configuration

Run commands from the repository root unless a step states otherwise.

1. Copy the root example file if `.env` does not already exist:

   ```sh
   cp .env.example .env
   ```

2. Edit the root `.env` with local values:

   ```dotenv
   POSTGRES_USER=cloudtracker
   POSTGRES_PASSWORD=replace_with_local_password
   POSTGRES_DB=cloud_asset_tracker
   CONTAINER_DATABASE_URL=postgresql+psycopg://cloudtracker:replace_with_local_password@db:5432/cloud_asset_tracker
   ```

3. Replace the password placeholder in both settings with the same local password.

The root `.env.example` defines the three `POSTGRES_*` variables and `CONTAINER_DATABASE_URL`. Compose expands those variables to configure the API connection.

| Variable | Consumer | Purpose |
| --- | --- | --- |
| `POSTGRES_USER` | PostgreSQL container | Initial database user |
| `POSTGRES_PASSWORD` | PostgreSQL container | Initial database password |
| `POSTGRES_DB` | PostgreSQL container | Initial database name |
| `CONTAINER_DATABASE_URL` | Compose | Connection URL passed to the API as `DATABASE_URL` |
| `DATABASE_URL` | Application and Alembic | SQLAlchemy connection URL |

Use `db` as the database hostname inside Compose. Keep the URL user, password, and database name consistent with the PostgreSQL settings. Percent-encode special characters in the URL credentials.

For optional host-side Python tools, copy `backend/.env.example` to `backend/.env` if that file does not already exist. Set its `DATABASE_URL` with the same credentials and `127.0.0.1` as the hostname:

```dotenv
DATABASE_URL=postgresql+psycopg://cloudtracker:replace_with_local_password@127.0.0.1:5432/cloud_asset_tracker
```

The application reads `backend/.env`; environment variables take precedence. Compose supplies `DATABASE_URL` directly, so `backend/.env` is not needed for the container workflow.

Use local credentials only. Keep `.env` files out of version control. PostgreSQL initialization settings apply when its data directory is empty; changing `.env` does not change credentials in an existing database volume.

## Docker Compose setup

After configuring the root `.env`:

1. Build the API image:

   ```sh
   docker compose build api
   ```

2. Start PostgreSQL and wait for its health check:

   ```sh
   docker compose up -d --wait db
   ```

3. Apply the database migrations as described in the next section.

4. Start the API:

   ```sh
   docker compose up -d api
   ```

5. Check the service status:

   ```sh
   docker compose ps
   ```

The API is available at `http://127.0.0.1:8000`. Open [Swagger UI](http://127.0.0.1:8000/docs) to inspect and call the endpoints. The OpenAPI schema is available at `/openapi.json`.

To inspect logs:

```sh
docker compose logs api db
```

To stop and remove the containers:

```sh
docker compose down
```

The `postgres_data` volume retains database records after this command. Adding `--volumes` deletes the volume and its data.

## Database migrations

**Docker Compose does not run migrations automatically.** The API startup command only starts Uvicorn. Apply migrations separately before using the asset endpoints, and again when new migrations are added.

With the API image built and PostgreSQL running, apply all pending migrations:

```sh
docker compose run --rm api alembic upgrade head
```

Check the database revision:

```sh
docker compose run --rm api alembic current
```

The current migration head is `7842ab6a58de`. It creates the `assets` table. These commands run from `/app` inside the temporary container, where `alembic.ini` is available. They use the same `DATABASE_URL` as the API.

## API endpoints

| Method | Path | Purpose | Success status |
| --- | --- | --- | --- |
| `GET` | `/health` | Return a static application health response | `200 OK` |
| `GET` | `/assets` | List all asset records | `200 OK` |
| `POST` | `/assets` | Create an asset record | `201 Created` |

### Check application health

```sh
curl http://127.0.0.1:8000/health
```

Response:

```json
{"status":"healthy"}
```

This endpoint does not query PostgreSQL or verify that migrations have been applied.

### Create an asset

```sh
curl -X POST http://127.0.0.1:8000/assets \
  -H 'Content-Type: application/json' \
  -d '{"name":"demo-api","environment":"local","migration_status":"not_started"}'
```

Example response (`201 Created`; generated values vary):

```json
{
  "id": 1,
  "name": "demo-api",
  "environment": "local",
  "migration_status": "not_started",
  "created_at": "2026-01-01T12:00:00Z"
}
```

| Request field | Required | Validation |
| --- | --- | --- |
| `name` | Yes | String; 1–150 characters after trimming whitespace |
| `environment` | Yes | String; 1–50 characters after trimming whitespace |
| `migration_status` | No | String; 1–50 characters after trimming whitespace; defaults to `not_started` |

Environment and migration status values are free-form labels, not enumerations. Invalid request data returns `422 Unprocessable Entity`. The database generates `id` and `created_at`.

### List assets

```sh
curl http://127.0.0.1:8000/assets
```

Example response after creating the asset above:

```json
[
  {
    "id": 1,
    "name": "demo-api",
    "environment": "local",
    "migration_status": "not_started",
    "created_at": "2026-01-01T12:00:00Z"
  }
]
```

An empty database returns `[]`. The endpoint has no pagination, filtering, or explicit sort order.

## Security considerations

Current safeguards are limited to the local setup:

- The API container runs as `appuser`, a non-root user.
- Published API and database ports bind to `127.0.0.1`.
- Containers communicate through the Compose network. This network is not configured with Docker's `internal: true` isolation setting.
- The backend Docker build excludes `.env` and `.env.*` files.
- Pydantic validates asset field types and lengths.

The application has no authentication, authorization, or application TLS configuration. Azure ingress provides HTTPS and a temporary IP allow rule. Any permitted source can read and create asset records. PostgreSQL uses the initialization user for application access; a separate least-privilege application role is not configured.

Treat this as a learning setup. Use synthetic asset data. Azure injects the database connection value through a Container Apps secret reference. The cloud database uses owner credentials. A dedicated application role remains needed.

No persistent centralized logging is configured. Actual scale-to-zero behavior and costs remain unverified. Terraform now manages six existing Azure resources, per the task record. Remote state contains database credentials and requires restricted access. Historical versions may contain credentials. Automatic version expiration is not configured. Concurrent state locking has not been independently tested. Secret provisioning remains external to Terraform. Application access controls, backups, recovery tests, and other production controls remain future work.

## Azure engineering handbook

Use the [Azure Cloud Engineering Handbook](docs/azure-handbook/README.md) for setup commands, architecture, verification steps, and troubleshooting. It separates recorded Azure work from planned deployment work. [Chapter 05 — Terraform Infrastructure as Code](docs/azure-handbook/05-terraform-infrastructure-as-code.md) covers adoption, remote state, and remaining limitations.

## Cloud deployment roadmap

ACR and Container Apps deployment are complete per the project task record. The API uses a user-assigned identity for registry pulls and Neon for data. Local `.env` files did not require changes. Runtime configuration selected the cloud database. The handbook documents the commands, verification results, and remaining work.

| Area | Status and next work |
| --- | --- |
| Azure Container Registry | Complete per task record: store and version application images |
| Azure Container Apps | Deployed with Consumption compute, secrets, and restricted HTTPS ingress |
| Terraform | Milestone 6 complete per task record: six resources adopted; Blob remote state enabled; ingress update applied, access restored, outputs persisted, and final plan has no changes; secret lifecycle remains external |
| Azure DevOps CI/CD | Next milestone: automate builds and deployments with workload identity federation |
| Azure Key Vault | Store and retrieve application secrets |
| Managed identities | ACR pull identity implemented; extend identity use where supported |
| Cloud database migration | Neon database and schema complete; data migration and Azure PostgreSQL Flexible Server remain future work |
| Azure Monitor and Application Insights | Collect application telemetry and configure monitoring |
| Cloud security | Define access controls, network restrictions, and deployment safeguards |
| Cost optimization | Review resource sizing, scaling, and operating costs |

These activities are independent learning objectives for this personal portfolio project.

## License

This project uses the [MIT License](LICENSE).
