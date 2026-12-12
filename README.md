# Mad Mallard Code

[![CI](https://github.com/drakeg/madmallards-code/actions/workflows/ci.yml/badge.svg)](https://github.com/drakeg/madmallards-code/actions/workflows/ci.yml) [![License](https://img.shields.io/github/license/drakeg/madmallards-code?logo=opensourceinitiative)](https://github.com/drakeg/madmallards-code/blob/main/LICENSE) [![Issues](https://img.shields.io/github/issues/drakeg/madmallards-code)](https://github.com/drakeg/madmallards-code/issues) [![Pull requests](https://img.shields.io/github/issues-pr/drakeg/madmallards-code)](https://github.com/drakeg/madmallards-code/pulls)\
[![Python 3.15](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)](Dockerfile) [![FastAPI](https://img.shields.io/badge/FastAPI-framework-009688?logo=fastapi&logoColor=white)](requirements.txt) [![MariaDB 11.8](https://img.shields.io/badge/MariaDB-11.8-003545?logo=mariadb&logoColor=white)](compose.yaml) [![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](compose.yaml)\
[![Ollama](https://img.shields.io/badge/Ollama-local%20models-111111)](https://github.com/ollama/ollama) [![Latest release](https://img.shields.io/github/v/release/drakeg/madmallards-code?include_prereleases)](https://github.com/drakeg/madmallards-code/releases)


**Mad Mallard Code** is a self-hosted AI coding workbench by **Mad Mallard Solutions**. It is a separate product from **Mad Mallards Adventures**, the only established plural brand.

A self-hosted AI coding platform, built iteratively with Scrum.

**Status:** Active pre-release development. Working LAN chat with local Ollama models, MariaDB-backed logins and conversation history, read-only repository browsing, AI-generated code diffs, public GitHub status, safe repository import and a host-only isolated Python test runner. **Automatic file edits and GitHub writes are not yet implemented.**

## Quick start

1. Copy `.env.example` to `.env` and **change both database passwords**.
2. Run `docker compose up --build -d` to apply Alembic migrations.
3. Run `docker compose exec -T app python -m app.bootstrap_admin --username admin` to create the first database-backed account; save its generated password.
4. Browse to `http://<mac-lan-ip>:8096` and sign in with the generated username and password.
5. Validate with `docker compose ps` and `curl http://localhost:8096/health`.

The application listens across the trusted LAN by default, with password-protected
browser and API endpoints. HTTP is unencrypted; do not expose it to the internet.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check app tests migrations scripts
pytest -q
```

## Product and planning

See [PRD](docs/PRD.md), [Architecture](docs/ARCHITECTURE.md), [Agile workflow](docs/AGILE.md),
[Backlog](docs/BACKLOG.md), [Sprint plan](docs/SPRINTS.md), and [Security](docs/SECURITY.md).

The Maitis #r045 material has not yet been supplied or integrated.


## Database migrations

`docker compose run --rm migrate` applies the latest schema safely. Schema changes
are handled by Alembic revisions in `migrations/versions`, not `create_all` on startup.
For local development, set `DATABASE_URL` before running `alembic upgrade head`.
Use `docker compose exec db mariadb -u $DB_USER -p $DB_NAME` only when shell
environment variables are intentionally configured; avoid printing passwords.

## Ollama integration (MMC-005)

Install and start Ollama on the Docker host, then pull a model such as `ollama pull qwen3:4b`.
The Compose web application connects to the host using `OLLAMA_BASE_URL`. If you run
Ollama on another trusted machine, configure its reachable URL in the ignored `.env`.

- `GET /api/v1/models` lists locally available models (cloud-backed Ollama entries are excluded).
- `POST /api/v1/models/chat` accepts `{"model":"qwen3:4b","messages":[{"role":"user","content":"Hi"}]}`
  and responds with newline-delimited JSON events of type `token`, `done`, or `error`.

The API also powers the browser chat and persistent conversations. All model endpoints
require database-backed login. The LAN HTTP connection is unencrypted and must
not be exposed to the internet.

## Browser chat (MMC-006)

Open http://localhost:8096 and select a local model. Start a conversation, enter a
question, and watch the response stream. Messages are persisted in MariaDB, so
you can return to earlier conversations after reloading the page.

This is a **trusted-LAN development build** with database-backed login.
Per-user conversation/workspace isolation, concurrency safety and agent write
permissions remain unfinished. Cancelling a response saves the question but not
a partial assistant answer. Do not expose it publicly.

## Read-only repository workspace browser

Create `workspaces/` in this project (or set `WORKSPACES_HOST_PATH` in `.env`
to an explicitly approved directory). Put individual repository folders directly
under it, for example `workspaces/myproject/`. Only this directory is mounted
into the application, **read-only**. Hidden files, symlinks, large files, and
common secret/configuration paths are excluded from file previews.

The `/api/v1/workspaces` endpoints provide workspace listing, directory trees,
and bounded text previews. This **does not grant the AI write or shell access**.
Login is required, but robust per-user workspace isolation is not yet implemented.
The default bind host allows trusted-LAN testing and should not be internet-exposed.

## Ask the AI about a repository file

Use the sidebar workspace browser to preview an allowed text file, then select
**Attach to next question**. The contents are transmitted to the configured
local Ollama instance only when you submit that question; they are not silently
included merely because you preview a file. Attachments are bounded to 24 KB.

File content is treated as untrusted reference data. This is a read-only coding
assistant increment, **not** a permission to modify files or execute commands.
Do not attach confidential text to any provider you do not control.

## Propose a code change without writing files

Open a repository text file in the sidebar and expand **Draft a proposed
replacement**. Edit the proposed text and select **Preview diff**. The API
compares it with the original and returns a unified diff with a SHA-256
staleness check. This is a **dry-run only**: there is no apply endpoint,
and the repository mount remains read-only.

## AI-generated file proposals

In the file preview panel, enter the requested code change and choose
**Generate AI diff**. The local model produces a candidate replacement, which
is returned as a read-only diff after rechecking the file SHA-256 baseline.
This does not grant file-editing access or execute model-generated commands.
Model output is untrusted; review every line.

## Docker build safety

Build context is restricted to runtime source, migrations, and requirements by
`.dockerignore`. Never commit credentials into runtime source or mount local
workspace credentials into the web app. To diagnose Docker
Desktop failures, use `docker info`, `docker compose ps`, and targeted Compose
logs, each with a timeout; do not delete volumes or restart the Docker engine
without checking other running workloads.

## Troubleshoot localhost:8096 safely

Run `python3 scripts/diagnose_deployment.py` on the Docker host. The report
identifies whether Docker Engine, the project containers, and the app health
endpoint respond within explicit timeouts. This does not modify or restart
containers; protect MariaDB data and unrelated running stacks during recovery.

## Integration checks in GitHub Actions

The `compose-smoke` CI job builds both application images, brings up an isolated
MariaDB + app stack on an ephemeral GitHub runner, and checks the homepage,
health endpoint and workspace API. It never operates on local Docker Desktop,
so a successful check does **not** mean the Mac deployment is healthy.

## Export a reviewed patch

After generating or editing a proposed diff, select **Download reviewed .patch**.
This downloads the unified diff to your browser without modifying repository files.
Review the patch and use `git apply --check <filename>.patch` in a trusted local
repository before any manual application. Never apply unreviewed AI-generated code.

## Access from other devices on your local network

Docker Compose publishes the web interface to all host interfaces by default
(`APP_BIND_HOST=0.0.0.0`). Find the Docker host's LAN IPv4 address and browse
to `http://<host-lan-ip>:8096` from any device on the same trusted network.
Use `APP_PORT` to customize the port. Use `APP_BIND_HOST=127.0.0.1` in your
local `.env` to disable LAN access.

**Security:** The service requires database-backed login but HTTP traffic is
unencrypted. Do not forward the port on your router or expose it to the internet,
public Wi-Fi or other untrusted networks. Per-user authorization and HTTPS are
required before wider deployment. MariaDB is not published to the host.

## LAN login protection

The web UI, chat APIs, repository browser, and AI diff APIs require a
MariaDB-backed login. Passwords are stored as Argon2 hashes, and only
SHA-256 hashes of opaque session tokens are stored in MariaDB. A session
expires after eight hours; **Sign out** deletes the server-side session.
Bootstrap the first account using the CLI above. No user password or
session-signing secret is configured through `.env`.

The development site uses HTTP on a trusted LAN. Network traffic, including
the login password and subsequent session cookie, is **not encrypted**.
Use HTTPS via a trusted reverse proxy or VPN before using it on untrusted
networks. Set `APP_COOKIE_SECURE=1` only when serving through HTTPS.
Never publish port 8096 to the public internet. Database users do not yet
provide per-user isolation of chats or workspaces.

## Database-backed login administration

After migrations, create the first administrator with:
`docker compose exec -T app python -m app.bootstrap_admin --username admin`.
Save the generated password securely; only its Argon2 hash is stored.
For an explicit password reset (which also revokes sessions):
`docker compose exec -T app python -m app.bootstrap_admin --username admin --rotate`.
Existing projects, chats and other database records remain untouched.
Never commit credentials. HTTP LAN traffic is not encrypted: use HTTPS or a VPN
before exposing the application beyond a trusted network.

## Read-only GitHub status (MMC-011)

The LAN interface now provides **Check GitHub** to inspect a public repository
using `owner/repo`, with its default branch, up to 12 branches, 12 open PRs,
and 10 recent CI runs. This uses GitHub's unauthenticated public REST API,
so rate limits apply and private repositories will not be exposed.
The app has **no GitHub token**, cannot push code, merge PRs, or modify GitHub.
Keep local login enabled. Future GitHub write integration will require scoped
credentials, consent, and an audit trail.

## Import public GitHub repositories into workspaces

From the Docker host, use `python3 scripts/import_public_repo.py owner/repo`
to shallow-clone a public repository into `workspaces/<repo>/`. The existing
read-only Docker mount immediately exposes its text files through the sidebar;
`.git` metadata and hidden files are excluded from previews. For an explicit
name, use `--name safe-folder-name`. If `WORKSPACES_HOST_PATH` points to a
custom approved host folder, pass that path with `--root`.

The importer accepts only GitHub HTTPS owner/repo identifiers, disables
interactive credentials, does not initialize submodules or use custom Git
hooks, times out after 120 seconds, and will not overwrite an existing
workspace. It does not grant the model file-write or shell access. Do not
import untrusted repositories for execution; files are reference data only.

## Sandboxed Python tests (MMC-010)

On the trusted Docker host, run `python3 scripts/run_isolated_tests.py <workspace>`
to execute the selected workspace's `unittest` test discovery in a disposable
Python 3.15 container. The image must already be present locally (`docker pull
python:3.15-slim` once, if required). This CLI is **not** exposed as an HTTP
endpoint and never mounts the Docker socket into the application. It binds
only the selected workspace **read-only**, disables networking, runs as an
unprivileged user with all capabilities dropped, limits CPU/memory/processes,
and enforces a 90-second timeout. It rejects zero discovered tests.

Only Python standard-library `unittest` suites are supported initially.
There is no generic shell-command execution, pip install, privileged mode,
or write access. Docker sandboxes reduce risk but are not a security boundary
against all kernel exploits; do not run untrusted code on sensitive machines
without further isolation. Future work: temporary copy-on-write workspaces,
pytest image support, and an explicit UI approval workflow.

## Workbench interface

The UI follows the bespoke design tokens in [`docs/BRAND.md`](docs/BRAND.md),
with a developer-focused workspace rail, responsive model toolbar, code-reading
surfaces and prompt starter cards. The underlying Bootstrap 5 and authenticated
APIs are unchanged. On small screens, use **Explore** to open the repository rail;
press Escape to close it. Use Cmd/Ctrl+K to start a conversation. Suggested
prompts populate the composer but never submit or contact Ollama automatically.

### Offline styling

Bootstrap 5.3.3 CSS is vendored in `app/static/vendor/bootstrap/` with the
upstream MIT license. The LAN web UI no longer depends on an external CSS CDN.
Keep the pinned version, license and checksum synchronized during updates.

## Product identity

The approved visual direction is the first mascot-led mallard and terminal logo concept, with an original scalable site SVG and an independent favicon in `app/static/brand/`. The brand lockup identifies **Mad Mallard Code**, with **by Mad Mallard Solutions** as the company credit. No Mad Mallards Adventures branding is used in this product. See [brand guidelines](docs/BRAND.md).

**Naming convention:** Default to **Mad Mallard** (singular) for products and company branding. **Mad Mallards Adventures** is intentionally plural. The existing repository URL and internal Docker/database identifiers are retained for compatibility, not as the product's public name.

## Conversation privacy and account ownership

Conversations are owned by the authenticated database user. Listing, viewing, or sending messages to another account's conversation returns no data (404 for direct IDs). New chat sessions record the account's ID server-side, not from client input. The additive `0003` migration preserves existing conversations and assigns pre-existing unowned chats to the administrator when available; the admin bootstrap handles records that still lack an owner. This does **not** yet provide separate repository workspace permissions or full production multi-tenancy. Keep LAN access trusted and use HTTPS before exposing credentials on untrusted networks.

## Shared workspace permissions

Until explicit per-user workspace grants are implemented, **only active administrator accounts** can browse the shared repository mount, preview files, attach repository files to model conversations, or request AI code proposals. Ordinary authenticated users can still use chat without attached repository files. The `workspaces` mount remains read-only; this is a deliberate fail-closed policy rather than a complete multi-tenant authorization solution. HTTPS is still required before using untrusted networks.

## White-label Brand Manager

A deployment can use its own product name, company name, colors and logo in the
login and application shell without forking the code or editing `.env`. Once
signed in as an administrator, select **Brand settings**. Changes are stored
in MariaDB; the application and login screens read the same settings.
Customer logos may be PNG, JPEG or WebP up to 512 KB. If a customer changes
the product/company name without uploading a logo, a customer wordmark is used
rather than displaying the default Mad Mallard logo. Full details and limits
are in [docs/BRAND.md](docs/BRAND.md).

**Scope:** This is one brand per deployment. Bundled third-party applications,
email templates, domains, reports and integrations are not yet automatically
rebranded. Required MIT and upstream license notices remain in the package.

### Portable customer brand package

The administrator's **Brand settings** dialog can export a JSON brand package
and import it on another installation without moving accounts, chats or database
credentials. Settings and optional logo transfer in one transaction. The JSON
may contain proprietary artwork and is not encrypted. See
[white-label integration standards](docs/WHITE_LABEL_INTEGRATIONS.md) for the
remaining third-party UI, SSO, packaging and license audits.

## Account profile and changing your password

After signing in, open **Profile** from the top navigation. Enter your current
password, a new unique password of at least 12 characters, and confirmation.
The server verifies your current Argon2-hashed password, revokes all existing
sessions, and asks you to sign in again. Both administrators and ordinary
members can change their own passwords. No credentials are stored in browser
local storage, emailed or exposed through the profile API.

**Security:** The LAN deployment currently uses HTTP. Set up HTTPS before
entering credentials from an untrusted network.

## From an AI diff to a testable project copy

Open a mounted repository in the **Repository explorer**, select a source file,
then expand **Draft a proposed replacement**. Describe a change and choose
**Generate AI diff** (or edit the proposed content yourself and choose **Preview
diff**). Review the proposed changes before proceeding. You can now select:

- **Download reviewed .patch** for manual Git application.
- **Download updated workspace ZIP** for a project copy containing the reviewed
  replacement file while leaving the source workspace untouched.

The ZIP is generated from the application's read-only repository mount and
contains up to 1,500 files / 32 MiB uncompressed; a single source file may be
at most 8 MiB. It excludes hidden files and directories (including `.git` and
`.env`), known private key and local database extensions, and symlinks. The
exporter rejects a changed baseline, excessive size or missing target. Because
hidden files such as `.github` and `.gitignore` are intentionally excluded,
this first export is for **inspection and local testing, not a release bundle**.
It never executes the proposed code, pushes to GitHub, overwrites the original,
or automatically merges anything. Review and test the downloaded copy before
using it. This is an intermediate step toward an approved staged-code and
pull-request workflow.

### Syntax preflight for reviewed changes

When you generate or preview a code change, the workbench automatically checks
syntax for **Python, JSON, TOML, and XML** against the current file's baseline.
Results appear below the proposal; choose **Recheck syntax** after a review.
Parsing requires no code execution, shell access, GitHub permissions or host
writes. A parsing error includes the diagnostic message and line when available.
Other languages, including JavaScript, report **not checked**, never a false
success. A successful syntax check is **not** a substitute for tests, security
review, type checking, or end-to-end verification. The ZIP export remains a
manual review action and does not automatically execute proposed code.

## Test a reviewed workspace export

On the trusted Docker host, review the downloaded ZIP and run
`python -m scripts.run_reviewed_tests /path/to/reviewed.zip --approve`.
The command stages a bounded temporary copy, reports its SHA-256 and runs the
existing restricted unittest sandbox. It removes staging files afterward and
never modifies the original repository. The existing local sandbox image is
required. No web execution endpoint or automatic approval is introduced.
