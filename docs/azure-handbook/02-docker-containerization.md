# 02 — Docker containerization

[Handbook index](README.md) · [Previous: Azure setup](01-azure-environment-setup.md) · [Next: ACR](03-azure-container-registry.md)

## Objective and prerequisites

Build the existing API image. Start the local database. Apply its schema with Alembic. Verify the API.

Use Docker Desktop with Compose v2 on macOS. Start Docker before use. Ports `8000` and `5432` must be available. Run commands from the repository root.

This chapter describes the inspected implementation. No Docker commands were executed for this documentation change.

## Architecture

An image contains application files and runtime dependencies. A container is an instance of an image. Container files are temporary unless persistent storage is attached.

```mermaid
flowchart LR
    client[Local client] -->|127.0.0.1:8000| api
    subgraph network[Compose default network]
        api[api: FastAPI and SQLAlchemy] -->|db:5432| db[(db: PostgreSQL 17)]
        migration[Alembic: temporary api container] --> db
        db --> volume[(postgres_data named volume)]
    end
    host[Optional local database client] -->|127.0.0.1:5432| db
```

Compose creates a shared network. Service discovery resolves `db` to the database container. Inside the API container, `localhost` means the API container itself.

The `postgres_data` volume mounts at `/var/lib/postgresql/data`. It retains PostgreSQL 17 data when containers are removed. It is not a backup. Compose can add a project prefix to its actual volume name.

## Dockerfile and build context

The source is [`backend/Dockerfile`](../../backend/Dockerfile).

| Instruction | Effect and reason |
| --- | --- |
| `FROM python:3.14-slim` | Provides Python 3.14 with a small operating system base |
| `WORKDIR /app` | Sets the working directory for later commands |
| `ENV PYTHONDONTWRITEBYTECODE=1` | Prevents Python bytecode files |
| `PYTHONUNBUFFERED=1` | Sends Python output without normal buffering |
| `COPY requirements.txt .` | Copies pinned dependencies before application files |
| `RUN pip install --no-cache-dir -r requirements.txt` | Installs dependencies without retaining the pip download cache |
| `groupadd` and `useradd` | Create the `appuser` system account and group |
| `COPY --chown=appuser:appuser . .` | Copies the build context with application ownership |
| `USER appuser` | Runs the application without root privileges |
| `EXPOSE 8000` | Documents the container port; it does not publish it |
| `CMD [...]` | Starts Uvicorn on `0.0.0.0:8000` |

Copying dependencies first lets Docker reuse that build layer when only application files change. The base image tag can change. A future controlled release should evaluate a base image digest and dependency updates.

[`backend/.dockerignore`](../../backend/.dockerignore) excludes `.env`, `.env.*`, virtual environments, Git data, and common caches. The `./backend` build context limits which files Docker can copy. The root `.env` is outside that context. Do not add secrets to other files in the context.

### CPU architecture

Apple Silicon uses ARM64. The cloud image target here is AMD64, also called x86-64. Compose sets `platform: linux/amd64` for the API. Docker Desktop can emulate this architecture. Emulated builds can be slower.

Azure Container Apps requires a supported Linux image. This handbook uses `linux/amd64`, as described in [Microsoft's container requirements](https://learn.microsoft.com/en-us/azure/container-apps/containers).

## Local procedure

### 1. Configure local variables

If the root `.env` does not exist, copy the example:

```bash
cp .env.example .env
```

Edit the local file privately. Replace its example password. Do not overwrite an existing `.env`. Do not commit credentials.

The root example already defines `CONTAINER_DATABASE_URL`. It uses Compose interpolation of the `POSTGRES_*` variables.

| Variable | Consumer | Purpose |
| --- | --- | --- |
| `POSTGRES_USER` | PostgreSQL | Initial user |
| `POSTGRES_PASSWORD` | PostgreSQL | Initial password |
| `POSTGRES_DB` | PostgreSQL | Initial database |
| `CONTAINER_DATABASE_URL` | Compose | Supplies the API connection value |
| `DATABASE_URL` | Application and Alembic | Configures SQLAlchemy through application settings |

Use the `postgresql+psycopg` driver scheme. The container URL must use host `db` and port `5432`. Keep credentials consistent with PostgreSQL initialization. Percent-encode special characters in URL credentials. Review Compose interpolation rules for literal dollar signs.

The application settings can read `backend/.env` for host execution. Environment variables take precedence. Compose supplies `DATABASE_URL` directly. It does not need `backend/.env`. The host-side example uses `127.0.0.1`; do not use that host inside the API container.

The deployed cloud API uses Neon through a runtime secret reference. Cloud migration commands use a temporary host environment override. Local `.env` files did not require changes. See [Chapter 04](04-azure-container-apps.md#runtime-configuration-and-unchanged-local-files) for the three runtime configurations.

### 2. Validate Compose configuration

```bash
docker compose config --quiet
```

`--quiet` validates without printing the expanded configuration. Success produces no output and exit code zero. Avoid plain `docker compose config` in shared logs. It can print resolved credentials.

### 3. Build the image

```bash
docker build \
  --platform linux/amd64 \
  -t cloud-asset-tracker:local \
  ./backend
```

`--platform` selects the target architecture. `-t` assigns the image name and tag. The final path sets the build context.

Verify the image architecture:

```bash
docker image inspect cloud-asset-tracker:local \
  --format '{{.Os}}/{{.Architecture}}'
```

Expected result: `linux/amd64`.

### 4. Start PostgreSQL

```bash
docker compose up -d --wait db
```

`-d` starts the service in the background. `--wait` waits for its health status. The health check uses `pg_isready`. It does not verify the application schema.

### 5. Apply migrations separately

```bash
docker compose run --rm api alembic upgrade head
```

`run` creates a temporary API container. `--rm` removes that container when it exits. `upgrade head` applies all pending schema revisions. The container runs in `/app`, where `alembic.ini` is available.

`backend/alembic/env.py` reads the application settings. It overrides the placeholder URL in `alembic.ini`. Do not edit that placeholder to store credentials.

Verify the revision:

```bash
docker compose run --rm api alembic current
```

The expected current revision is `7842ab6a58de (head)`. This revision creates `assets`. Logging details can differ. API startup does not run migrations.

### 6. Start both services

```bash
docker compose up -d
```

Compose starts the API after the database health check passes. Its restart policy is `unless-stopped`.

### 7. Verify service status

```bash
docker compose ps
```

Expect the API to be running. Expect the database to be healthy. The API has no Compose health check.

### 8. Verify API behavior

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status":"healthy"}
```

This static endpoint does not check the database.

```bash
curl http://localhost:8000/assets
```

A new, migrated database returns `[]`. Existing data produces a JSON array of assets. A successful response checks database access and the asset query. If local IPv6 resolution fails, use `127.0.0.1`.

Use `http://localhost:8000/docs` for Swagger UI. `POST /assets` creates assets. There are no update or delete endpoints.

### 9. Stop the environment when finished

```bash
docker compose down
```

This removes containers and the Compose network. It retains the named volume. Adding `--volumes` deletes stored database data. Do not use that option without an explicit data removal decision.

## Troubleshooting

| Symptom | Cause or check | Action |
| --- | --- | --- |
| Cannot connect to Docker daemon | Docker Desktop is stopped | Start Docker Desktop; verify `docker info` |
| `Database URL required` | Compose variable is missing or empty | Check the private root `.env` configuration |
| Database connection refused | Wrong host or database not ready | Use `db:5432` inside Compose; check database health |
| Password authentication failed | URL and database credentials differ | Check local settings; existing volume credentials do not change with `.env` |
| Relation `assets` does not exist | Migration is missing | Run `alembic upgrade head` in the temporary API container |
| Port already allocated | Another process uses a published port | Stop the conflicting local process before retrying |
| Image architecture error | Image target differs from runtime | Rebuild with `--platform linux/amd64` |
| Health succeeds but assets fail | Health does not test PostgreSQL | Check migration status and database connectivity |

Use `docker compose logs api db` for diagnosis. Review logs privately before sharing. Remove any sensitive values.

## Security and cost

The API and database ports bind to `127.0.0.1`. The Compose network does not set `internal: true`. Non-root execution reduces privileges but does not provide API access control.

The API has no authentication, authorization, or application TLS configuration. The database uses its initialization user. A separate application role with limited permissions is not configured. Use synthetic data and local credentials.

Local containers use host CPU, memory, and disk. Named volumes retain disk space after shutdown. Review Docker Desktop licensing for the intended use. Cloud costs start with cloud services, not these local commands.

## Completion checklist

- [ ] Compose validates without printing secrets.
- [ ] The image reports `linux/amd64`.
- [ ] PostgreSQL is healthy.
- [ ] Alembic reports `7842ab6a58de` as current head.
- [ ] Both services run.
- [ ] `/health` returns the expected JSON.
- [ ] `/assets` returns a JSON array.
- [ ] Local secrets remain outside version control.

## Official references

- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker build context](https://docs.docker.com/build/concepts/context/)
- [Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker volumes](https://docs.docker.com/engine/storage/volumes/)
- [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- [Azure Container Apps container requirements](https://learn.microsoft.com/en-us/azure/container-apps/containers)
