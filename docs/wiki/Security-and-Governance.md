# Security and governance

Lyst is designed for defence in depth: permissions are checked in code at every service boundary, never left to a
prompt; storage is encrypted at rest; SQL is parsed and allow-listed; generated code runs in a separate locked-down
process; every consequential action is audited. **No certification is claimed.** The threat model, controls with
their tests, and residual risks are in [docs/SECURITY.md](https://github.com/MoRohn/lyst/blob/main/docs/SECURITY.md).

## Encryption and keys

- **Encrypted at rest.** Every workspace is its own DuckDB file encrypted with AES-GCM under a key derived (HMAC-SHA256)
  from the master key.
- **The master key lives outside the data**: a mounted secret file, OpenBao, the OS credential store, or an
  environment variable from an orchestrator. Lyst never silently generates a key beside the database; with no anchor
  the engine starts in **setup mode** and shows a recovery copy once. `lyst rotate-master-key` re-keys everything,
  with rollback if anything fails before the swap.
- **Credentials are never configuration.** Keys and passwords are entered once in Settings, tested with the provider's
  least-privileged call, sealed with **AES-256-GCM envelope encryption**, and never shown, returned, logged or held in
  the interface again. `.env` files refuse secret-shaped names. OpenBao is supported for enterprise secret storage.
- **A hash-chained credential audit trail** shows "Audit chain: intact/broken" in Settings and is verified at startup.

## Access control

| Control | How |
|---|---|
| Identity | OIDC sign-in (code flow with PKCE, JWKS verification, domain allow-list, expiring sessions) or API tokens stored as SHA-256 hashes |
| Roles | viewer < editor < admin < owner per workspace; every service call goes through `Guard.require`; unknown actions are denied and denials audited |
| Isolation | One encrypted file per workspace; a query can name only its own workspace's datasets |
| SQL guard | SQLGlot parse, one read-only statement, no table functions, a deny list of file and system functions, column and row policies, a row limit |
| Defence in depth | Every DuckDB connection runs with external access off and configuration locked, so even a guard bypass cannot read files |
| Row policies | By user or role, applied inside the SQL guard on every path: analyst, SQL, MCP, dashboards and monitors |
| Recent authentication | Connecting, replacing or revoking credentials needs a session issued within 15 minutes |

## Data classification and policy

Four levels plus personal, financial and regulated tags. A **versioned policy** decides who reads each level and what
may reach an external model or an export, enforced in the data service, the model gateway and the exporters rather
than in prompts. Publishing is refused when an analysis read restricted data.

## Models and untrusted content

Model output is advisory. User text and retrieved content reach a model wrapped as data, no permission depends on
model output, external providers receive nothing unless the workspace allows it and then only redacted text, and
**dataset rows are never sent**. The adversarial suite covers prompt injection, conflicting definitions, missing
data, misleading correlation, join fan-out and stale sources.

## Sandboxes

- **Workbench Python** runs on policy-filtered inputs with no network and no access to Lyst's keys (macOS
  sandbox-exec verified; Linux bubblewrap written).
- **Skills** run in an isolated interpreter that cannot import `lyst.secrets` or read the environment, and register
  only after another role approves.
- **Lyst Apps** render in a sandboxed iframe (opaque origin, `default-src 'none'`): no network, storage, cookies or
  page access.

## Governance

- **Approvals that explain themselves**: the action, why, what it affects, how to undo it and its risk. Shared
  definitions and contracts change only when an admin other than the proposer approves.
- **Speech never authenticates or authorises.** Voice cannot approve, delete, send or export.
- **Cost and value without invented ROI**: model cost, tokens, compute and connector work by person, task or purpose,
  beside verified answers and reuse.
- **Audit in words**: "A memory saved · Avery Lin · 2 min ago".

## Quality gates

On every pull request CI runs the tests, ruff, the license gate and the **evaluation gate**: 24 evaluation cases with
independently computed answers against a recorded baseline. A change that makes an answer wrong, slower or costlier
fails the build. Fault-injection tests check that a failure part-way through ingestion, export, import, webhooks,
events, the SDK or the workbench leaves nothing half done.

## Licence

[GNU AGPL-3.0-only](https://github.com/MoRohn/lyst/blob/main/LICENSE). If you run a modified Lyst as a network
service, you must offer its users the modified source (AGPL section 13). Every dependency is AGPL-compatible
([SBOM](https://github.com/MoRohn/lyst/blob/main/docs/SBOM.md)).

## Known residual risks

From [docs/GAPS.md](https://github.com/MoRohn/lyst/blob/main/docs/GAPS.md): OIDC has been tested against a stub
provider, not yet a real IdP; the skill sandbox is process isolation with an allow-list, not a kernel sandbox; Lyst
serves plain HTTP and expects TLS at a reverse proxy; losing the master key makes the data unrecoverable, by design.

**Next:** [Operations and deployment](Operations-and-Deployment.md)
