# White-label integration and packaging standards

Mad Mallard Code is a one-brand-per-installation, self-hosted product. This is not yet a multi-tenant SaaS or a guarantee that every third-party tool has a native white-label UI.

## Component inventory

| Component | Customer-facing surface | Current integration | Outstanding gate |
| --- | --- | --- | --- |
| FastAPI / Jinja2 workbench | Login, chat, workspace, code proposals | Database-backed customer identity, logo, favicon, theme | Check all new pages, emails and exports for branding consistency |
| Bootstrap 5.3.3 | CSS only; no upstream product UI | Locally bundled, themed | Preserve bundled upstream MIT notice |
| MariaDB 11.8 | Headless database | No upstream GUI exposed | Audit redistribution conditions before bundling commercial images |
| Ollama and local models | Inference API | No third-party Ollama UI bundled | Verify Ollama and each model's distribution/license restrictions |
| GitHub API | Explicit external links, PR and CI details | Public API results, no embedded GitHub UI | Brand/trademark compliance, private repository authorization, SSO |
| Docker Compose | Deployment only | Configurable LAN port and persistent DB | Validate runtime platform terms, backup/restore, deploy targets |

**Upstream notices:** root `LICENSE` and `app/static/vendor/bootstrap/LICENSE` must remain in the packaged source. Do not hide legally required credits merely to white-label a UI.

## Third-party component acceptance criteria

1. **Rights:** verify license, required notices, source obligations, trademarks and distribution rights. Don't assume every open-source asset can be rebranded.
2. **Brand:** map names, logos, favicon, UI colors, page metadata, notifications, exported documents and email templates to customer settings.
3. **Identity:** reuse permitted unified login and role mapping; do not spring extra upstream logins on customers.
4. **Experience:** consistent navigation, terminology, layout, accessibility, errors and mobile behavior.
5. **Infrastructure:** customer-controlled Docker/hardware/cloud deployment, persistent storage, backups, upgrades and documented port/database options.
6. **Isolation:** protect each customer's data, credentials and administrator actions; limit upstream integration privileges.
7. **Verification:** test real workflows, including upstream UI/branding drift during upgrades, and clearly disclose any partial integration.

A matching color on an outer sidebar does **not** count as holistic white-labeling when the underlying app still exposes incompatible vendor branding or independent accounts.

## Portable branding package (schema 1)

Administrators can export `brand-package.json` with the `format`, `schema_version`, `settings` and optional `logo_base64` fields. Import validates all content and applies one atomic database transaction.

**Never include** user accounts, sessions, passwords, API credentials, chat history or database URLs. The JSON is **not encrypted**, and an image logo may be proprietary, so store and share it securely. Open-source licenses are retained separately in the installed distribution.

## Next prioritized milestones

- TLS / customer domain configuration and secure deployment profiles.
- Branded email, onboarding, reports and export templates.
- Granular workspace roles and white-label delegated administration.
- Third-party adapter contracts with verified branding methods and licensing obligations.
- Customer-ready release packaging, upgrade and rollback tests.

**Commercial hypothesis (unvalidated):** SMB engineering teams and managed service providers may pay for a branded local coding platform with reliable setup, support and updates. No customer demand, pricing acceptance or revenue is claimed.
