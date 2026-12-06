# Production CI/CD & Observability Stack: Library Loan Management

A containerized full-stack app (FastAPI + SolidJS + PostgreSQL + Redis) behind an
Nginx reverse proxy. It ships with a three-stage GitHub Actions pipeline that
lints, tests, scans, builds, pushes to GHCR and deploys over SSH with automatic
rollback. A Prometheus + Grafana stack monitors it, and a cron-driven backup
script snapshots its data.

[![CI/CD](https://github.com/abdulkareemakn/Production-CICD-Observability-Stack_AlchemistDigitalSolution/actions/workflows/deploy.yml/badge.svg)](https://github.com/abdulkareemakn/Production-CICD-Observability-Stack_AlchemistDigitalSolution/actions/workflows/deploy.yml)

**Live deployment:** <https://observability.abdulkareem.me> · **Grafana:** <https://observability.abdulkareem.me/grafana/>

## Architecture

```mermaid
flowchart LR
    user([Browser]) -->|":443 HTTPS"| caddy

    subgraph host[Docker host / VPS]
        subgraph edge[edge network]
            caddy["caddy (profile: tls)<br/>Let's Encrypt TLS, HSTS"]
            proxy["proxy<br/>Nginx: routing, gzip,<br/>security headers, rate limits"]
            app["app<br/>Nginx serving SolidJS build"]
            api["api<br/>FastAPI + uvicorn<br/>/api/health, /metrics"]
            grafana["grafana<br/>dashboards"]
        end
        subgraph data["data network (internal)"]
            db[("db<br/>PostgreSQL 18")]
            redis[("redis<br/>cache")]
        end
        subgraph mon["monitoring network (internal, profile: monitoring)"]
            prometheus["prometheus"]
            cadvisor["cadvisor<br/>container CPU / RAM / uptime"]
        end

        caddy -->|"127.0.0.1:8080"| proxy
        proxy -->|"/"| app
        proxy -->|"/api/*"| api
        proxy -->|"/grafana/*"| grafana
        api --> db
        api --> redis
        prometheus -->|"scrape /metrics"| api
        prometheus -->|scrape| cadvisor
        grafana -->|PromQL| prometheus
        db -.-> pgvol[(postgres-data)]
        redis -.-> redisvol[(redis-data)]
    end

    subgraph gha[GitHub Actions: deploy.yml]
        j1["1 · Lint, test & scan<br/>hadolint · shellcheck · ruff · pytest<br/>tsc · pnpm audit · Trivy fs"]
        j2["2 · Build & push<br/>compose build · smoke tests<br/>Trivy image · push :sha to GHCR"]
        j3["3 · Deploy & verify<br/>SSH → deploy.sh<br/>health check · auto rollback"]
        j1 --> j2 --> j3
    end

    j2 -->|images| ghcr[(GHCR)]
    ghcr -->|docker compose pull| host
    j3 -->|SSH| host
```

On the server, every request enters through Caddy (TLS) and then the Nginx `proxy`
container, which is bound to localhost only. Postgres and Redis sit on the `data` network, which is marked
`internal: true`, so they are unreachable from outside and have no outbound
internet access. Only the API bridges the `edge` and `data` networks.

## Folder structure

```
.
├── .github/workflows/deploy.yml   3-job CI/CD pipeline
├── backend/                       FastAPI API, multi-stage non-root Dockerfile
│   ├── app/cache.py               Redis read-through cache
│   ├── app/routers/health.py      structured /api/health
│   └── tests/                     pytest API tests
├── frontend/                      SolidJS SPA served by unprivileged Nginx
├── nginx/                         reverse proxy image + default.conf
├── caddy/Caddyfile                TLS termination on the server (profile: tls)
├── monitoring/                    Prometheus config, Grafana provisioning + dashboard
├── scripts/
│   ├── backup.sh                  Postgres + Redis snapshots, 7-day retention
│   ├── backup.cron                crontab entry
│   └── deploy.sh                  server-side deploy with rollback
├── compose.yaml
└── .env.example
```

## Services

| Service | Image | Networks | Notes |
| ------- | ----- | -------- | ----- |
| `proxy` | built from `nginx/` (nginx-unprivileged) | edge | `${HTTP_PORT:-80}` → 8080; routing, gzip, headers, rate limits |
| `app` | built from `frontend/` | edge | Static SPA, non-root |
| `api` | built from `backend/` (python:3.12-alpine) | edge, data, monitoring | Non-root `app` user, exposes `/metrics` internally |
| `db` | postgres:18-alpine | data | `postgres-data` volume |
| `redis` | redis:8.12-alpine | data | AOF persistence, 128 MB LRU, `redis-data` volume |
| `prometheus` | prom/prometheus:v3.16.0 | monitoring | Profile `monitoring`, 15-day retention |
| `grafana` | grafana/grafana:13.3.2 | edge, monitoring | Profile `monitoring`, served under `/grafana/` |
| `cadvisor` | ghcr.io/google/cadvisor:v0.61.1 | monitoring | Profile `monitoring`, per-container CPU / RAM / uptime |

### Container hardening

- Multi-stage builds: the build toolchains (uv, node, pnpm) never reach the final images.
- Alpine runtime images. Every custom image runs as a non-root user (`app`, `nginx`).
- `.dockerignore` in every build context excludes `.git`, `.env*`, `node_modules`,
  `.venv`, local databases and backups.
- A `HEALTHCHECK` instruction in each Dockerfile, plus Compose healthchecks for the
  stock images. `depends_on: condition: service_healthy` orders startup:
  db/redis → api → proxy.

## Nginx

- `/` → `app:8080`, `/api/*` → `api:8000` (keep-alive upstream), `/grafana/` → Grafana.
- Gzip for text, JSON, JS, CSS and SVG.
- Headers: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy`, `Permissions-Policy`, and `server_tokens off`.
- Rate limiting with `limit_req_zone`, keyed on client IP, returning `429`:
  - `/api/auth/*`: 5 requests/minute, burst 5 (brute-force protection)
  - `/api/*`: 10 requests/second, burst 20

The pipeline checks the auth limit by sending 10 rapid requests and expecting a `429`.

### HTTPS

On the server the `tls` profile starts **Caddy** (`caddy/Caddyfile`) on ports
80/443. It obtains and renews the Let's Encrypt certificate for `$DOMAIN`,
redirects HTTP to HTTPS, adds HSTS and forwards to the Nginx proxy. The proxy
is then bound to `127.0.0.1:8080` only. Nginx trusts `X-Forwarded-For` from
private/loopback addresses (`set_real_ip_from`), so rate limits apply per real
client rather than to Caddy.

## Health endpoint

`GET /api/health`:

```json
{
  "status": "ok",
  "version": "0.1.0",
  "uptime_seconds": 5321.4,
  "memory_rss_bytes": 91226112,
  "checks": { "database": "ok", "redis": "ok" }
}
```

- `status` is `ok`, `degraded` (Redis down, so the cache is bypassed and the API
  keeps serving) or `down` (database unreachable, HTTP **503**).
- `GET /api/health/live` is a dependency-free liveness probe used by the container `HEALTHCHECK`.

## Environment variables

Copy `.env.example` to `.env`. It is the only file you need for Docker Compose.
`.env` is gitignored, and no secrets are hardcoded.

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | none | Database credentials; Compose builds the API's `DATABASE_URL` from them |
| `CACHE_TTL_SECONDS` | `30` | TTL of cached API responses |
| `HTTP_BIND` / `HTTP_PORT` | `0.0.0.0` / `80` | Host address and port for the Nginx proxy; `127.0.0.1` / `8080` on the server behind Caddy |
| `IMAGE_PREFIX` | `library-loan` | Image name prefix; on the server `ghcr.io/abdulkareemakn/library-loan` |
| `IMAGE_TAG` | `local` | Image tag; `deploy.sh` sets it to the commit SHA |
| `COMPOSE_PROFILES` | `monitoring` | `monitoring` starts Prometheus, Grafana and cAdvisor; `tls` starts Caddy. The server uses `monitoring,tls` |
| `DOMAIN` | `localhost` | Hostname Caddy serves and requests a certificate for |
| `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD` | `admin` / `change-me` | Grafana admin login |
| `GRAFANA_ROOT_URL` | `http://localhost/grafana/` | Public Grafana URL |

`backend/.env.example` covers running the API outside Docker (SQLite, optional Redis).

## Local development

```bash
cp .env.example .env
docker compose up -d --build --wait
```

- App: <http://localhost>
- API docs: <http://localhost/api/docs>
- Health: <http://localhost/api/health>
- Grafana: <http://localhost/grafana/>

Backend tests:

```bash
cd backend
uv sync
uv run pytest
```

## CI/CD pipeline

`.github/workflows/deploy.yml` runs on pushes and pull requests to `main`.

| Job | What it does | Fails on |
| --- | ------------ | -------- |
| **1. Lint, test & security scan** | `docker compose config`, Hadolint (3 Dockerfiles), ShellCheck, Ruff, pytest, `promtool check config`, `tsc`, `pnpm audit`, Trivy filesystem scan (dependencies, secrets, misconfig) | Any lint or test failure, a critical npm advisory, a fixable CRITICAL vulnerability |
| **2. Build & push** | Builds `ghcr.io/<owner>/library-loan-{frontend,api,proxy}:<sha>`, starts the stack, smoke tests `/api/health`, `/api/books`, `/`, the security headers and the auth rate limit, runs a Trivy scan on each image, then pushes to GHCR (on push only) | Unhealthy stack, failed smoke test, CRITICAL image vulnerability |
| **3. Deploy & verify** | On push to `main`: SSH to the server, check out the commit and run `scripts/deploy.sh <sha>`, which pulls the images, waits for healthy containers and polls `/api/health`. If the check fails it redeploys the previous SHA (recorded in `.deploy/current`). The job then checks the public `/api/health` | Failed deploy or health check: the job goes red and GitHub sends a failure notification |

Pull requests run jobs 1–2 without pushing or deploying.

### Proof of passing runs

![Passing pipeline](docs/screenshots/actions-run.png)
![Trivy scan](docs/screenshots/trivy.png)
![Grafana dashboard](docs/screenshots/grafana.png)

## Cloud deployment (VPS)

The live instance runs on a Debian 13 VPS (4 GB RAM) as a non-sudo `deploy`
user in the `docker` group, with Docker Engine and the Compose plugin installed.

One-time server setup:

```bash
git clone https://github.com/abdulkareemakn/Production-CICD-Observability-Stack_AlchemistDigitalSolution.git ~/library-loan
cd ~/library-loan
cp .env.example .env
```

Then edit `.env`: strong `POSTGRES_PASSWORD` and `GRAFANA_ADMIN_PASSWORD`,
`IMAGE_PREFIX=ghcr.io/abdulkareemakn/library-loan`, `COMPOSE_PROFILES=monitoring,tls`,
`DOMAIN=<domain>`, `HTTP_BIND=127.0.0.1`, `HTTP_PORT=8080` and
`GRAFANA_ROOT_URL=https://<domain>/grafana/`. Install cron (`sudo apt install cron`)
and add the backup line from `scripts/backup.cron` with `crontab -e`.

Point the domain's A record at the server (DNS only, not proxied) and allow
inbound TCP 80/443 in the cloud firewall.

The server must be able to pull from GHCR. Either make the three
`library-loan-*` packages public (GitHub → Packages → Package settings), or run
`docker login ghcr.io` on the server with a `read:packages` token.

Repository settings → Secrets and variables → Actions:

| Kind | Name | Value |
| ---- | ---- | ----- |
| Secret | `DEPLOY_HOST` | Server IP or hostname |
| Secret | `DEPLOY_USER` | SSH user |
| Secret | `DEPLOY_SSH_KEY` | Private key whose public half is in that user's `authorized_keys` |
| Secret | `DEPLOY_KNOWN_HOSTS` | Output of `ssh-keyscan <host>` |
| Variable | `DEPLOY_PATH` | `/home/deploy/library-loan` |
| Variable | `DEPLOY_URL` | `https://<domain>` (no trailing slash) |

Also create a `production` environment under Settings → Environments.

Manual deploy or rollback on the server:

```bash
cd ~/library-loan
git fetch && git checkout <sha> && ./scripts/deploy.sh <sha>
```

## Observability

### Logging

Every service uses the `json-file` log driver with `max-size: 10m` and
`max-file: 3`, capping each container at about 30 MB of logs. View them with
`docker compose logs -f <service>`.

### Monitoring

- **Prometheus** scrapes the API's `/metrics` (request rate, latency histograms,
  status codes via `prometheus-fastapi-instrumentator`), cAdvisor and itself
  every 15 s.
- **cAdvisor** exports per-container CPU, memory and start time.
- **Grafana** is provisioned with the Prometheus datasource and a
  *Library Loan: Overview* dashboard: API up and uptime, request rate,
  p50/p95/p99 latency, 5xx rate, per-container CPU, memory and uptime.

`/metrics` is only reachable on the internal monitoring network. Nginx does not route it.

## Backups

`scripts/backup.sh` writes `backups/postgres_<timestamp>.sql.gz` (pg_dump) and
`backups/redis_<timestamp>.rdb.gz` (RDB snapshot), then deletes snapshots older
than 7 days. Each file is written as `.partial` and renamed only on success, so
a failed run never leaves a truncated backup. Override with `BACKUP_DIR` and
`RETENTION_DAYS`.

```cron
30 2 * * * /home/deploy/library-loan/scripts/backup.sh >> /home/deploy/library-loan/backups/backup.log 2>&1
```

Restore Postgres:

```bash
gunzip -c backups/postgres_<ts>.sql.gz | docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"
```
