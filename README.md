# Zero-Downtime Microservice Stack: CI/CD & Observability

A containerized 3-tier app (FastAPI + SolidJS + PostgreSQL + Redis) behind an
Nginx reverse proxy that load balances two API replicas. It ships with a
three-stage GitHub Actions pipeline that lints, tests, scans, builds, pushes to
GHCR and deploys over SSH with automatic rollback. Prometheus, Grafana, cAdvisor
and Node Exporter monitor it, and a cron-driven backup script snapshots its data.

[![CI/CD](https://github.com/abdulkareemakn/DevOps-Microservice-CICD-Observability_AlchemistDigitalSolution/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/abdulkareemakn/DevOps-Microservice-CICD-Observability_AlchemistDigitalSolution/actions/workflows/ci-cd.yml)

**Live deployment:** none currently; the stack runs locally or on any Docker host.
The deploy job is skipped unless a `DEPLOY_HOST` repository variable is set.

## Architecture

```mermaid
flowchart LR
    user([Browser]) -->|":443 HTTPS"| caddy

    subgraph host[Docker host / VPS]
        subgraph edge[frontend-net]
            caddy["caddy (profile: tls)<br/>Let's Encrypt TLS, HSTS"]
            proxy["proxy<br/>Nginx: routing, gzip,<br/>headers, CSP, rate limits"]
            app["app<br/>Nginx serving SolidJS build"]
            api1["api-1<br/>FastAPI + uvicorn"]
            api2["api-2<br/>FastAPI + uvicorn"]
            grafana["grafana<br/>dashboards"]
        end
        subgraph data["backend-net (internal)"]
            db[("db<br/>PostgreSQL 18")]
            redis[("redis<br/>cache")]
        end
        subgraph mon["monitoring-net (internal, profile: monitoring)"]
            prometheus["prometheus<br/>scrape + alert rules"]
            cadvisor["cadvisor<br/>container CPU / RAM / uptime"]
            node["node-exporter<br/>host CPU / RAM"]
        end

        caddy -->|"127.0.0.1:8080"| proxy
        proxy -->|"/"| app
        proxy -->|"/api/*"| api1
        proxy -->|"/api/*"| api2
        proxy -->|"/grafana/*"| grafana
        api1 --> db
        api1 --> redis
        api2 --> db
        api2 --> redis
        prometheus -->|"scrape /metrics"| api1
        prometheus -->|"scrape /metrics"| api2
        prometheus -->|scrape| cadvisor
        prometheus -->|scrape| node
        grafana -->|PromQL| prometheus
        db -.-> pgvol[(postgres-data)]
        redis -.-> redisvol[(redis-data)]
    end

    subgraph gha[GitHub Actions: ci-cd.yml]
        j1["1 · Lint, test & scan<br/>hadolint · shellcheck · ruff · pytest<br/>tsc · pnpm audit · promtool · Trivy fs"]
        j2["2 · Build & push<br/>compose build · smoke · load balance<br/>Trivy image · push :sha + :latest"]
        j3["3 · Deploy & verify<br/>SSH → deploy.sh<br/>health check · auto rollback"]
        j1 --> j2 --> j3
    end

    j2 -->|images| ghcr[(GHCR)]
    ghcr -->|docker compose pull| host
    j3 -->|SSH| host
```

On the server, every request enters through Caddy (TLS) and then the Nginx
`proxy` container, which is bound to localhost only. Postgres and Redis sit on
the `backend-net` network, which is marked `internal: true`, so they are
unreachable from outside and have no outbound internet access. Only the API
replicas bridge `frontend-net` and `backend-net`.

## Folder structure

```
.
├── .github/workflows/ci-cd.yml    3-job CI/CD pipeline
├── backend/                       FastAPI API, multi-stage non-root Dockerfile
│   ├── app/cache.py               Redis read-through cache
│   ├── app/routers/health.py      structured /api/health with instance name
│   └── tests/                     pytest API tests
├── frontend/                      SolidJS SPA served by unprivileged Nginx
├── nginx/                         reverse proxy image + default.conf
├── caddy/Caddyfile                TLS termination on the server (profile: tls)
├── monitoring/
│   ├── prometheus/prometheus.yml  scrape config
│   ├── prometheus/alerts.yml      alert rules
│   └── grafana/                   provisioning + dashboard
├── scripts/
│   ├── backup.sh                  Postgres + Redis snapshots, 7-day retention
│   ├── backup.cron                crontab entry
│   └── deploy.sh                  server-side deploy with rollback
├── compose.yaml
└── .env.example
```

## Services

| Service | Image | Networks | CPU / memory limit | Notes |
| ------- | ----- | -------- | ------------------ | ----- |
| `api-1` | built from `backend/` (python:3.12-alpine) | frontend-net, backend-net, monitoring-net | 0.50 / 256M | Non-root `app` user, `/metrics` on the monitoring network |
| `api-2` | same image as `api-1` | frontend-net, backend-net, monitoring-net | 0.50 / 256M | Second replica behind the proxy |
| `app` | built from `frontend/` | frontend-net | 0.25 / 64M | Static SPA, non-root |
| `proxy` | built from `nginx/` (nginx-unprivileged) | frontend-net | 0.25 / 64M | `${HTTP_PORT:-80}` → 8080; routing, headers, rate limits |
| `db` | postgres:18-alpine | backend-net | 0.50 / 512M | `postgres-data` volume |
| `redis` | redis:8.12-alpine | backend-net | 0.25 / 192M | AOF persistence, 128 MB LRU, `redis-data` volume |
| `prometheus` | prom/prometheus:v3.16.0 | monitoring-net | 0.50 / 512M | Profile `monitoring`, 15-day retention, alert rules |
| `cadvisor` | ghcr.io/google/cadvisor:v0.61.1 | monitoring-net | 0.25 / 256M | Profile `monitoring`, per-container metrics |
| `node-exporter` | quay.io/prometheus/node-exporter:v1.9.1 | monitoring-net | 0.10 / 64M | Profile `monitoring`, host metrics |
| `grafana` | grafana/grafana:13.3.2 | frontend-net, monitoring-net | 0.50 / 512M | Profile `monitoring`, served under `/grafana/` |
| `caddy` | caddy:2.10-alpine | frontend-net | 0.25 / 64M | Profile `tls`, Let's Encrypt TLS |

Limits use `deploy.resources.limits`, which Compose applies on the plain
`docker compose up` path.

### Image size optimization

| Image | Base image | Final | Change | Target |
| ----- | ---------- | ----- | ------ | ------ |
| `library-loan-api` | `python:3.12-alpine` (74 MB) | **140 MB** | 245 MB → 140 MB (−43%) | <150 MB |
| `library-loan-frontend` | `nginx/nginx-unprivileged:1.31.9-alpine` (82.5 MB) | **95.6 MB** | Vite/pnpm build stage discarded | <150 MB |
| `library-loan-proxy` | `nginx/nginx-unprivileged:1.31.9-alpine` (82.5 MB) | **82.5 MB** | Config-only layer | <150 MB |

The API image installs plain FastAPI and uvicorn instead of the `standard`
extras, drops bytecode compilation, and removes pip, ensurepip, idlelib,
tkinter, tests and other unused stdlib packages from the runtime stage. That
took the first build from 245 MB to 140 MB. The frontend ships only the static
`dist/` output, and the proxy image adds nothing but `default.conf`. All three
application images stay below the 150 MB target.

### Container hardening

- Multi-stage builds: the build toolchains (uv, node, pnpm) never reach the final images.
- Alpine runtime images. Every custom image runs as a non-root user (`app`, `nginx`).
- `.dockerignore` in every build context excludes `.git`, `.env*`, `node_modules`,
  `.venv`, local databases and backups.
- A `HEALTHCHECK` instruction in each Dockerfile, plus Compose healthchecks for the
  stock images. `depends_on: condition: service_healthy` orders startup:
  db/redis → api-1/api-2 → proxy → caddy.
- CPU and memory caps on every service.

## Nginx

- `/` → `app:8080`, `/api/*` → the `api_upstream` pool, `/grafana/` → Grafana.
- `api_upstream` lists `api-1` and `api-2` with `least_conn`, passive failure
  handling (`max_fails`, `fail_timeout`) and `proxy_next_upstream`.
- Gzip for text, JSON, JS, CSS and SVG.
- Headers: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, and
  `server_tokens off`.
- Rate limiting with `limit_req_zone`, keyed on client IP, returning `429`:
  - `/api/auth/*`: 5 requests/minute, burst 5 (brute-force protection)
  - `/api/*`: 10 requests/second, burst 20

The CSP allows only same-origin scripts, styles, fonts and connections, with
`'unsafe-inline'` for styles because Kobalte sets inline style attributes.

### Load balancing proof

```console
$ for i in $(seq 1 8); do curl -fsS http://localhost/api/health | jq -r .instance; sleep 0.2; done
api-1
api-2
api-1
api-2
api-1
api-2
api-1
api-2
```

The `instance` field is the container hostname, so alternating values show the
proxy distributing requests across both replicas. The CI pipeline runs the same
check and fails if fewer than two instances answer.

### Rate limiting proof

```console
$ for i in $(seq 1 10); do curl -s -o /dev/null -w '%{http_code}\n' http://localhost/api/auth/login; done | sort | uniq -c
      6 404
      4 429
```

The first requests reach the API (which has no `/api/auth/login` route) and the
rest are rejected by the proxy once the 5r/m burst is spent.

### HTTPS

On the server the `tls` profile starts **Caddy** (`caddy/Caddyfile`) on ports
80/443. It obtains and renews the Let's Encrypt certificate for `$DOMAIN`,
redirects HTTP to HTTPS, adds HSTS and forwards to the Nginx proxy. The proxy
is then bound to `127.0.0.1:8080` only. Nginx trusts `X-Forwarded-For` from
private/loopback addresses (`set_real_ip_from`), so rate limits apply per real
client rather than to Caddy.

For a local name such as `localhost` Caddy cannot get a public certificate and
falls back to its internal CA, so the same profile gives self-signed local TLS
without external DNS or certificates.

## Health endpoint

`GET /api/health`:

```json
{
  "status": "ok",
  "instance": "api-1",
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
| `IMAGE_PREFIX` | `library-loan` | Image name prefix; CI publishes `ghcr.io/abdulkareemakn/devops-microservice`; on the server set the same value |
| `IMAGE_TAG` | `local` | Image tag; `deploy.sh` sets it to the commit SHA |
| `COMPOSE_PROFILES` | `monitoring` | `monitoring` starts Prometheus, Grafana, cAdvisor and Node Exporter; `tls` starts Caddy. The server uses `monitoring,tls` |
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

`.github/workflows/ci-cd.yml` runs on pushes and pull requests to `main`.

| Job | What it does | Fails on |
| --- | ------------ | -------- |
| **1. Lint, test & security scan** | `docker compose config`, Hadolint (3 Dockerfiles), ShellCheck, Ruff, pytest, `promtool check config`/`check rules`, `tsc`, `pnpm audit`, Trivy filesystem scan (dependencies, secrets, misconfig) | Any lint or test failure, a critical npm advisory, a fixable CRITICAL vulnerability |
| **2. Build & push** | Builds `ghcr.io/<owner>/devops-microservice-{frontend,api,proxy}:<sha>`, starts the stack, smoke tests `/api/health`, `/api/books`, `/`, the security headers and the auth rate limit, checks that both API replicas answer, runs a Trivy scan on each image, then pushes the commit-SHA and `latest` tags to GHCR (on push only) | Unhealthy stack, failed smoke test, one replica answering, CRITICAL image vulnerability |
| **3. Deploy & verify** | On push to `main`, when `DEPLOY_HOST` is set: SSH to the server, check out the commit and run `scripts/deploy.sh <sha>`, which pulls the images, waits for healthy containers and polls `/api/health`. If the check fails it redeploys the previous SHA (recorded in `.deploy/current`). The job then checks the public `/api/health`. Skipped when no host is configured. | Failed deploy or health check: the job goes red and GitHub sends a failure notification |

Pull requests run jobs 1–2 without pushing or deploying.

### Proof of passing runs

![Passing pipeline](docs/screenshots/actions-run.png)
![Trivy scan](docs/screenshots/trivy.png)
![Grafana dashboard](docs/screenshots/grafana.png)

## Cloud deployment (VPS)

The stack targets a small Debian VPS (2–4 GB RAM) with a non-sudo `deploy`
user in the `docker` group, Docker Engine and the Compose plugin installed.
The deploy job is skipped when `DEPLOY_HOST` is unset, so CI stays green
without a server.

One-time server setup:

```bash
git clone https://github.com/abdulkareemakn/DevOps-Microservice-CICD-Observability_AlchemistDigitalSolution.git ~/library-loan
cd ~/library-loan
cp .env.example .env
```

Then edit `.env`: strong `POSTGRES_PASSWORD` and `GRAFANA_ADMIN_PASSWORD`,
`IMAGE_PREFIX=ghcr.io/abdulkareemakn/devops-microservice`, `COMPOSE_PROFILES=monitoring,tls`,
`DOMAIN=<domain>`, `HTTP_BIND=127.0.0.1`, `HTTP_PORT=8080` and
`GRAFANA_ROOT_URL=https://<domain>/grafana/`. Install cron (`sudo apt install cron`)
and add the backup line from `scripts/backup.cron` with `crontab -e`.

Point the domain's A record at the server (DNS only, not proxied) and allow
inbound TCP 80/443 in the cloud firewall.

The server must be able to pull from GHCR. Either make the three
`devops-microservice-*` packages public (GitHub → Packages → Package settings), or run
`docker login ghcr.io` on the server with a `read:packages` token.

Repository settings → Secrets and variables → Actions:

| Kind | Name | Value |
| ---- | ---- | ----- |
| Variable | `DEPLOY_HOST` | Server IP or hostname; when unset the deploy job is skipped |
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

- **Prometheus** scrapes both API replicas' `/metrics` (request rate, latency
  histograms, status codes via `prometheus-fastapi-instrumentator`), cAdvisor,
  Node Exporter and itself every 15 s.
- **cAdvisor** exports per-container CPU, memory and start time, filtered to this
  stack with the `com.library-loan.stack` label.
- **Node Exporter** exports host CPU, memory and filesystem metrics.
- **Grafana** is provisioned with the Prometheus datasource and a
  *Library Loan: Overview* dashboard: API up and uptime, request rate,
  p50/p95/p99 latency, 5xx rate, per-container CPU, memory and uptime, host CPU
  and memory, and the number of firing alerts.

`/metrics` is only reachable on the internal monitoring network. Nginx does not route it.

### Alert rules

`monitoring/prometheus/alerts.yml` is loaded by Prometheus and validated in CI:

| Alert | Condition | For |
| ----- | --------- | --- |
| `APIServiceDown` | `up{job="api"} == 0` | 1m |
| `APIErrorRateHigh` | 5xx share of API requests above 5% | 5m |
| `APILatencyHigh` | API p95 latency above 1 s | 5m |
| `ContainerMemoryHigh` | container working set above 80% of its limit | 10m |

Inspect them from the Prometheus API:

```bash
docker compose exec prometheus wget -qO- http://localhost:9090/api/v1/rules | jq '.data.groups[].rules[] | {name, state}'
```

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
