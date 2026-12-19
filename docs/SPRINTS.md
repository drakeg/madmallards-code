# Sprint roadmap

Each sprint is two weeks; dates are assigned at sprint planning, not assumed.

| Sprint | Goal | Exit |
|---|---|---|
| 1 | Foundation | Compose app starts, API and UI respond, CI green, docs ready |
| 2 | Local AI chat | Stream local model reply and restore session |
| 3 | Safe workspaces | Edit files and test in isolated sandbox |
| 4 | GitHub workflows | Create a tested, reviewable PR |
| 5 | Autonomous tasks | Plan, execute, recover with approvals |
| 6 | Release candidate | Dashboard and audited release tests |

## Sprint 1 execution
- MMC-001 architecture, docs and repository: in progress
- MMC-002 Compose with database and health checks: in progress
- MMC-003 persistence models/migrations implemented; test and PR review pending
- MMC-004 Bootstrap 5 shell: in progress
- Test and CI validation required before declaring completion

## Sprint 2 implementation candidate

- MMC-005 local Ollama adapter, model discovery, streaming API, mock tests
- MMC-006 responsive browser chat and persisted sessions (following increment)

## MMC-006 — Usable browser chat increment

- Responsive Bootstrap 5 chat composer and conversation sidebar
- Model selector backed by installed local Ollama models
- NDJSON response streaming with stop button
- MariaDB persistence for user and assistant messages
- Conversation history reload and automated API tests

Still out of scope: GitHub code-edit agents, multi-user security, concurrency locks, token budgets.

## MMC-008 — Read-only workspace discovery increment

- Bind only an administrator-selected dedicated host directory, read-only, into the app
- Expose workspace list, safe directory tree and text preview API endpoints
- Explicitly reject hidden files, known secrets, symlinks, traversal and large/binary files
- Provide file preview in the web interface without execution or editing
- Remaining: authorized workspace provisioning and isolated write-capable agent workers

## MMC-009 — Explicit read-only file context (increment)

- Attach one reviewed repository text file to a chat turn using a visible UI action
- Server revalidates workspace path, extension and 24 KB attachment limit
- File content sent as untrusted reference, not an executable agent instruction
- Persistent user question remains separate from transient attached source text
- No file editing or executable tool grants in this increment

## MMC-009 — Reviewed change proposals (next increment)

- Preview a proposed complete-file replacement as a unified diff
- Check SHA-256 baseline to reject stale edits and preserve source files
- No apply endpoint, filesystem modification, or shell execution
- Manual reviewer approval and isolated write-enabled workers remain future work

## MMC-022 — Local AI-generated proposals

- Selected local Ollama model generates proposed complete-file text on request
- Source path and SHA-256 baseline checked before and after inference
- No write/apply endpoint; model output shown only as a diff
- Incomplete and oversized responses rejected

## MMC-024 — Docker Compose integration smoke test

- Build and start the actual FastAPI + MariaDB stack on an ephemeral CI runner
- Confirm Alembic migrations complete before app becomes healthy
- Verify HTTP health, browser composer markup and workspace API
- Bound build/start/log/cleanup operations to avoid indefinite CI hangs
- Preserve all volumes on the user's local Docker host (CI only)

## MMC-025 — Export reviewed patches

- Download the current reviewed unified diff as a patch file
- Hide stale patch download after navigating to another file or a failed preview
- Never automatically apply or execute the downloaded patch

## LAN accessibility

- Configurable `APP_BIND_HOST`, default all interfaces for LAN testing
- Keep MariaDB container-only and retain named volume
- Validate binding and health from host LAN IP
- Backlog: mandatory authentication for any shared or internet deployment

## MMC-026 — LAN access protection

- Fail-closed single-user password gate for browser and APIs
- Signed, time-limited HTTP-only session, logout, login throttling
- Authentication smoke checks in CI and negative security tests
- Next backlog: HTTPS termination and individual user accounts

## MMC-027 — Access credential bootstrap

- One-command local password/signing-secret generation
- No database configuration changes and no committed secrets
- Atomic writes, restrictive file permissions, and explicit rotation
- Tests for missing `.env`, symlink handling and credential preservation

## MMC-028 — Database user accounts and revocable sessions

- Alembic migration adds users and auth_sessions without touching existing chats
- Argon2 password hashes and short-lived opaque cookie tokens, server-side revocation
- Explicit admin bootstrap/reset CLI; no credentials in .env or repository
- Updated authentication regression tests and full Compose login smoke test

## MMC-011 — Public GitHub status increment

- Show public repository metadata, branches, open PRs and recent CI conclusions
- Validate owner/repo, limit response sizes and restrict upstream to GitHub API
- Do not require tokens, credentials, repository writes or other GitHub permissions
- Add mocked HTTP tests including rate-limit, missing repo and invalid input
- Remaining: authorized private repos and state-changing PR/branch workflows

## MMC-008 — Public repository provisioning increment

- Add safe host-side import of explicit public GitHub owner/repo identifiers
- Shallow clone without token, interactive prompts, hooks, or submodules
- Stage then rename to avoid partial imports; refuse overwriting workspaces
- Keep the application mount read-only and credentials outside source control
- Add tests for input safety, non-overwrite, failure cleanup and timeout
- Remaining: authorized private repositories, authenticated GUI provisioning

## MMC-010 — Restricted host-side test runner increment

- One fixed Python unittest discovery command, not arbitrary shell execution
- Disposable container, network disabled, non-root, read-only repo mount
- CPU/memory/PID limits, reduced privileges and execution timeout
- Validate workspace location and forbid symlink workspaces
- Fail closed on absent tests, timeouts, missing Docker or test errors
- Remaining: isolated writable agent worker and authenticated approval UI

## MMC-029 — Creative Studio workbench UI

- Preserve working Bootstrap 5, local model chat, file explorer, code diff review and GitHub pulse
- Replace generic dark/light framing with an original developer workbench design system
- Add mobile sidebar controls, accessible labels/focus, reduced-motion CSS and starter prompts
- Test the existing widget IDs, actual JS syntax, responsive breakpoints and UI asset availability
- Document brand tokens and design provenance without claiming a finalized logo

## MMC-030 — Conversation search and offline app shell

- Filter stored conversation titles locally without additional API calls
- Keep the desktop chat and repository rail within the viewport; retain responsive mobile flow
- Bundle pinned Bootstrap 5.3.3 CSS with upstream MIT license (no runtime CDN dependency)
- Preserve authenticated API behavior and existing MariaDB data
- Verify browser reflow at 390, 768, 1024 and 1440px and conversation filter interactions

## MMC-033 — Conversation ownership isolation

- Resolve active database-backed session to a server-side user ID
- Add nullable owner ID migration to preserve existing conversations
- Backfill unowned historical conversations to the administrator (migration or bootstrap)
- Scope list, retrieve and AI message streams to the authenticated owner
- Return 404 for foreign conversation IDs and deny before model/file context operations
- Test two-user isolation and migration/legacy preservation
- Next: per-user workspace permissions, authorization roles and HTTPS

## MMC-034 — Fail-closed shared workspace permissions

- Limit shared host repository browser, file previews, and AI proposals to active administrators
- Enforce administrator checks before injecting workspace files into chat context
- Keep ordinary authenticated users able to use chat without repository attachments
- Add negative authorization tests for non-admin and disabled admin users
- Next: explicit per-user workspace grants, HTTPS termination, and audited permissions management

## MMC-035 — Database-backed white-label identity MVP

- Add singleton brand configuration migration preserving existing users and chats
- Provide admin GUI for company/product names, tagline, theme colors and logo
- Serve login/workbench branding and logo without runtime external dependencies
- Reject invalid colors, control characters, SVG/script uploads and oversized logos
- Keep all brand modifications admin-only and core license notices intact
- Test default identity, custom identity, persistence, upload/remove and access control
- Next: customer domains, SMTP/email branding, unified third-party app shell and adapter audits

## MMC-036 — Portable customer brand package

- Export versioned, credential-free brand settings and optional logo.
- Import with one atomic DB transaction and strict validation.
- Add administrator-only export/import controls and regression tests.
- Publish upstream integration branding and licensing acceptance gates.

## MMC-037 — Profile and password rotation

- Add prominent Profile navigation linking to a branded account page
- Display signed-in username and account role from database identity
- Verify existing password before accepting a new password (minimum 12 characters)
- Rate-limit incorrect attempts and reject mismatched/reused passwords
- Invalidate all user sessions after rotation and redirect to login
- Keep non-admin users permitted to manage only their own credentials
- Verify origin protections, disabled/expired sessions and privacy via regression tests

## MMC-038 — Export a reviewed updated workspace ZIP

- After previewed diff, export a complete bounded project copy with one changed file
- Verify the reviewed baseline hash and reject changed content or stale revisions
- Exclude symlinks, hidden/secret files and unbounded or oversized repositories
- Keep original workspace strictly read-only and perform no code execution
- Require administrator access like all other shared repository operations
- Next: test-run staging copies and gated GitHub PR creation with clear audit trail

## MMC-039 — Non-executing syntax preflight

- Validate proposed Python, JSON, TOML and XML with Python standard-library parsers
- Check baseline hash and administrator permissions before validation
- Report explicit passed / failed / not-checked statuses; include diagnostic line
- Automatically run after diff preview and allow manual recheck
- Never execute untrusted code, invoke external tools or modify the repository
- Next: isolated tests for reviewed working copies and approved GitHub PR workflow

## MMC-040 — Reviewed archive sandbox (host-only increment)

- Require explicit CLI approval of a reviewed workspace ZIP.
- Reject unsafe paths, nonregular files, duplicate paths and oversized archives.
- Stage temporarily, identify the archive by SHA-256 and reuse restricted unittest runner.
- Clean staging on completion or failure; leave originals untouched.
- Remaining: GUI test results, durable audit history and approval-backed GitHub writes.
