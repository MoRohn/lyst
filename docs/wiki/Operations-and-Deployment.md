# Operations and deployment

## Deployment profiles

`LYST_PROFILE` picks one of four profiles; `lyst doctor` checks that the installation keeps the profile's promises.

| Profile | For |
|---|---|
| `local` (default) | A workstation: `uv run lyst start` runs everything from one terminal |
| `offline` | A local model only, no catalog refresh or telemetry, webhooks to private addresses only |
| `server` | A shared installation: OIDC sign-in and TLS at the proxy |
| `portable` | A self-contained installation that moves between machines |

## A workstation or single server

`uv run lyst start` runs the engine and the interface and opens http://localhost:8501. With no master key the
first page initialises encryption from the engine host (loopback only); `lyst init` does the same from a terminal and
`lyst init --recovery` restores a saved key on a rebuilt machine. Headless Linux without Secret Service: mount the key
file or inject `LYST_MASTER_KEY` from your service manager (systemd `LoadCredential=` works well). See
[Getting started](Getting-Started.md).

## Docker Compose

```bash
cp .env.example .env            # non-secret settings only
python -c 'import secrets;print(secrets.token_hex(32))' > secrets/LYST_MASTER_KEY   # keep a copy offline
docker compose up -d --build    # engine on 127.0.0.1:8770, interface on :8501
docker compose exec engine lyst token you@example.com --owner-of acme   # first owner token, until OIDC is on
```

Both containers run as a non-root user with a read-only root filesystem, no Linux capabilities and
`no-new-privileges`. Only the engine mounts the data volume; the interface holds no data. Put a TLS-terminating
reverse proxy (Caddy, nginx, Traefik) in front. An air-gapped stack with a local model is in `deploy/offline/`.
Both Compose files are written but **not yet run on a Docker host**
([docs/DEPLOYMENT.md](https://github.com/MoRohn/lyst/blob/main/docs/DEPLOYMENT.md)).

## Sign-in

Connect a sign-in provider in Settings (issuer, client id, client secret), or set the `LYST_OIDC_*` variables. Any
OIDC provider works: Keycloak, Authentik, Dex, Zitadel or a commercial IdP. Lyst uses the authorization code flow
with PKCE, verifies the ID token against the provider's JWKS, requires a verified email, can restrict email domains,
and issues a session that expires after `LYST_SESSION_HOURS` (12). Signing in grants no workspace: an admin adds
members by email. Without OIDC, `lyst token <email>` issues a bearer token.

## Health and diagnostics

- `lyst doctor` (and `GET /v1/diagnostics`) checks the installation end to end and gives a fix for each problem,
  without printing any key, token, path or data. **Settings › Advanced › Health** shows the same checks.
- `GET /health` answers while the control database answers, including in setup mode.
- A **supervisor** watches for stalled steps, queued work past its deadline, stale approvals and overdue schedules,
  and an **operations report** covers queues, run times, failures by class and spend against budget.

## Logs, metrics and traces

- **Logs** are JSON lines with `request_id` and `task_id`; every response carries `X-Request-Id`.
- **Metrics** at `GET /metrics` in Prometheus format: requests, tasks by status, step time by capability, model calls
  by outcome, model cost, queue depth, in-flight calls and workers. `LYST_METRICS_TOKEN` protects the endpoint.
- **Traces**: set `LYST_OTEL_ENDPOINT` and Lyst exports OpenTelemetry spans for requests, tasks, steps and model calls.

## Backup and restore

```bash
lyst backup /backups/lyst-$(date +%F)      # online, consistent, still encrypted
lyst restore /backups/lyst-2026-11-04      # engine stopped; checks the key opens every file first
lyst prune                                  # retention for events, calls, query history and notifications
```

Backups are atomic and schedulable, never contain the master key, and are each followed by a **restore drill** with
the measured recovery point and time against your targets. Keep the master key separately: a backup is unreadable
without it.

## Moving a workspace

`lyst export WS FILE` seals a whole workspace (data, definitions, knowledge and history, never credentials) with a
passphrase (scrypt, chunked AES-GCM; tampering and truncation are refused). `lyst import FILE` brings it in as a
**new workspace** with schedules and monitors paused, members mapped and history renumbered, rolling back on failure.

## Upgrades

Schema migrations run automatically at start and only add. Back up before an upgrade.

## Commands

| Command | What it does |
|---|---|
| `lyst start [--no-browser] [--check]` | Encryption, engine and interface in one terminal; safe to rerun |
| `lyst status [--json]` / `lyst stop` | Show or stop the Lyst that `lyst start` launched here |
| `lyst serve` / `lyst ui` | Run the API and workers (`:8770`) or the interface (`:8501`) on their own |
| `lyst token EMAIL [--owner-of WS] [--hours N]` | Issue an API token, optionally creating a workspace |
| `lyst init [--recovery] [--fresh]` / `lyst rotate-master-key` | Initialise or restore encryption (`--fresh` moves old data aside first); re-key everything (engine stopped) |
| `lyst doctor [--json] [--no-network]` | Check the installation and say how to fix each problem |
| `lyst export WS FILE` / `lyst import FILE` | Seal a workspace into a pack; bring one in as a new workspace |
| `lyst backup DEST` / `lyst restore SRC` | Encrypted backup while running; verified restore (engine stopped) |
| `lyst prune` | Apply retention |
| `lyst eval` | Score the question bank against independent answers |

Prefix each with `uv run` in a checkout. Ports move with `LYST_PORT` and `LYST_UI_PORT`; data lives in `LYST_HOME`.

## Performance

Measured on the development machine and recorded in
[docs/PERFORMANCE.md](https://github.com/MoRohn/lyst/blob/main/docs/PERFORMANCE.md), with the load test in
`scripts/load_test.py`. Lyst runs one engine process per set of database files
([docs/decisions/0001-duckdb-single-writer.md](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0001-duckdb-single-writer.md)).

**Next:** [API, SDK and integrations](API-SDK-and-Integrations.md)
